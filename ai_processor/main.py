#!/usr/bin/env python3
"""
EventDetect - AI Processor
Analyzes camera video stream, detects objects, and sends notifications.
"""

import os
import time
import json
import base64
import logging
import queue
from datetime import datetime, time as dt_time
from typing import List, Dict, Any, Optional
from pathlib import Path
from collections import deque
from threading import Lock, Thread
import cv2
import numpy as np
import requests
from requests.adapters import HTTPAdapter
import socketio

import torch
original_torch_load = torch.load
def patched_torch_load(*args, **kwargs):
    kwargs.setdefault('weights_only', False)
    return original_torch_load(*args, **kwargs)
torch.load = patched_torch_load

from ultralytics import YOLO
from dotenv import load_dotenv

from object_categories import get_classes_for_category

load_dotenv()
os.environ['OPENCV_FFMPEG_CAPTURE_OPTIONS'] = 'rtsp_transport;tcp'

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

COCO80_CLASS_NAMES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat",
    "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack",
    "umbrella", "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball",
    "kite", "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket",
    "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple",
    "sandwich", "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
    "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse",
    "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator",
    "book", "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush"
]


class VideoStream:
    """Thread for continuous camera frame reads."""

    def __init__(self, src: str, name: str = "VideoStream"):
        """
        Initialize frame reader thread.

        Args:
            src: Video source (RTSP URL, file path, USB camera ID)
            name: Thread name
        """
        self.stream = cv2.VideoCapture(src, cv2.CAP_FFMPEG)
        self.name = name
        self.stopped = False
        self.latest_frame = None
        self.frame_lock = Lock()
        self.grabbed = False

        if isinstance(src, str) and src.startswith('rtsp'):
            self.stream.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        logger.info(f"VideoStream '{self.name}' initialized for: {src}")

    def start(self):
        """Start frame reader thread."""
        thread = Thread(target=self.update, name=self.name, daemon=True)
        thread.start()
        logger.info(f"Thread '{self.name}' started")
        return self

    def update(self):
        """Continuous frame reads in a background thread."""
        while not self.stopped:
            if not self.stream.isOpened():
                logger.warning(f"Stream '{self.name}' is closed")
                self.stopped = True
                break

            grabbed, frame = self.stream.read()

            if not grabbed:
                logger.warning(f"Failed to read frame from stream '{self.name}'")
                self.stopped = True
                break

            with self.frame_lock:
                self.latest_frame = frame
                self.grabbed = grabbed

    def read(self):
        """
        Get latest read frame.

        Returns:
            tuple: (grabbed, frame) - same format as cv2.VideoCapture.read()
        """
        with self.frame_lock:
            return self.grabbed, self.latest_frame.copy() if self.latest_frame is not None else None

    def is_opened(self) -> bool:
        """Check whether stream is open."""
        return self.stream.isOpened() and not self.stopped

    def stop(self):
        """Stop frame reader thread."""
        self.stopped = True
        logger.info(f"Stopping thread '{self.name}'")

    def release(self):
        """Release stream resources."""
        self.stop()
        if self.stream.isOpened():
            self.stream.release()
        logger.info(f"Released stream resources for '{self.name}'")


class PerformanceMonitor:
    """System performance monitor."""

    def __init__(self, window_size: int = 30):
        self.frame_times = deque(maxlen=window_size)
        self.last_time = time.time()

    def update(self):
        """Update timing measurements."""
        current_time = time.time()
        self.frame_times.append(current_time - self.last_time)
        self.last_time = current_time

    def get_fps(self) -> float:
        """Return average FPS."""
        if not self.frame_times:
            return 0.0
        avg_time = sum(self.frame_times) / len(self.frame_times)
        return 1.0 / avg_time if avg_time > 0 else 0.0

    def get_avg_processing_time(self) -> float:
        """Return average processing time in ms."""
        if not self.frame_times:
            return 0.0
        return (sum(self.frame_times) / len(self.frame_times)) * 1000


class MotionDetector:
    """Class for motion detection in a video stream."""

    def __init__(self, threshold: int = 25, min_area: int = 1000, roi: Optional[tuple] = None):
        self.threshold = threshold
        self.min_area = min_area
        self.roi = roi
        self.background_subtractor = cv2.createBackgroundSubtractorMOG2(
            detectShadows=True,
            history=500,
            varThreshold=16
        )

    def detect_motion(self, frame: np.ndarray) -> bool:
        """Detect motion in a frame."""
        if self.roi:
            x, y, w, h = self.roi
            frame = frame[y:y+h, x:x+w]

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        fg_mask = self.background_subtractor.apply(gray)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel)
        fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(
            fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        for contour in contours:
            if cv2.contourArea(contour) > self.min_area:
                return True

        return False


class ObjectDetector:
    """Class for object detection using YOLOv8."""

    def __init__(self, model_path: str = "yolov8n.pt"):
        self.resolution = int(os.getenv('DETECTION_RESOLUTION', 640))
        use_onnx = os.getenv('USE_ONNX', 'true').lower() == 'true'

        if use_onnx and model_path.endswith('.pt'):
            onnx_path = model_path.replace('.pt', '.onnx')
            try:
                if not os.path.exists(onnx_path):
                    logger.info(f"Exporting model to ONNX: {onnx_path}")
                    temp_model = YOLO(model_path)
                    temp_model.export(format='onnx', imgsz=self.resolution)
                self.model = YOLO(onnx_path, task='detect')
                logger.info(f"Loaded ONNX model: {onnx_path}")
            except Exception as e:
                logger.warning(f"ONNX export/load failed: {e}. Falling back to PyTorch model.")
                self.model = YOLO(model_path)
                logger.info(f"Loaded YOLOv8 model (fallback): {model_path}")
        else:
            self.model = YOLO(model_path)
            logger.info(f"Loaded YOLOv8 model: {model_path}")

        self.class_names = self._resolve_model_names()
        self._missing_class_name_warned = False

    @staticmethod
    def _normalize_names(names: Any) -> Optional[Any]:
        if isinstance(names, dict) and names:
            return names
        if isinstance(names, (list, tuple)) and len(names) > 0:
            return names
        return None

    def _resolve_model_names(self) -> Any:
        for names in (
            getattr(self.model, "names", None),
            getattr(getattr(self.model, "model", None), "names", None),
        ):
            normalized = self._normalize_names(names)
            if normalized is not None:
                return normalized

        logger.warning("Model class names unavailable; falling back to COCO80 class names.")
        return COCO80_CLASS_NAMES

    def _class_name_for_id(self, class_id: int, result_names: Any = None) -> str:
        for names in (
            self._normalize_names(result_names),
            self.class_names,
        ):
            if isinstance(names, dict):
                value = names.get(class_id, names.get(str(class_id)))
                if value is not None:
                    return str(value)
            elif isinstance(names, (list, tuple)) and 0 <= class_id < len(names):
                return str(names[class_id])

        if not self._missing_class_name_warned:
            logger.warning("Could not resolve class names for detections; using class_<id> fallback labels.")
            self._missing_class_name_warned = True
        return f"class_{class_id}"

    def detect_objects(self, frame: np.ndarray, confidence: float = 0.5) -> List[Dict[str, Any]]:
        """Detect objects in a frame."""
        results = self.model(frame, conf=confidence, verbose=False, imgsz=self.resolution)

        detected_objects = []
        for result in results:
            boxes = result.boxes
            if boxes is not None:
                result_names = getattr(result, "names", None)
                for box in boxes:
                    class_id = int(box.cls[0])
                    confidence = float(box.conf[0])
                    class_name = self._class_name_for_id(class_id, result_names)
                    x1, y1, x2, y2 = box.xyxy[0].tolist()

                    detected_objects.append({
                        'class_name': class_name,
                        'confidence': confidence,
                        'bbox': [x1, y1, x2, y2]
                    })

        return detected_objects

    def draw_detections(self, frame: np.ndarray, detected_objects: List[Dict[str, Any]],
                       ignored_classes: List[str] = None) -> np.ndarray:
        """Draw bounding boxes with labels for detected objects."""
        if ignored_classes is None:
            ignored_classes = []

        annotated_frame = frame.copy()

        for obj in detected_objects:
            class_name = obj['class_name']
            confidence = obj['confidence']
            x1, y1, x2, y2 = [int(coord) for coord in obj['bbox']]

            if class_name.lower() in [cls.lower() for cls in ignored_classes]:
                color = (128, 128, 128)
                text_color = (200, 200, 200)
            else:
                color = (0, 255, 0)
                text_color = (255, 255, 255)

            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)

            label = f"{class_name}: {confidence:.1%}"
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.6
            thickness = 2
            (text_width, text_height), baseline = cv2.getTextSize(label, font, font_scale, thickness)

            cv2.rectangle(annotated_frame,
                         (x1, y1 - text_height - baseline - 10),
                         (x1 + text_width + 10, y1),
                         color, -1)

            cv2.putText(annotated_frame, label,
                       (x1 + 5, y1 - baseline - 5),
                       font, font_scale, text_color, thickness)

        return annotated_frame


class RuleChecker:
    """Class for loading and evaluating rules with indexed storage."""

    def __init__(self, backend_url: str, http_session: Optional[requests.Session] = None):
        self.backend_url = backend_url
        self._http_session = http_session or requests
        self.rules_by_id: Dict[str, dict] = {}
        self.rules_by_camera: Dict[str, List[dict]] = {}
        self._category_cache: Dict[str, List[str]] = {}
        self._lock = Lock()

    @property
    def rules(self) -> List[dict]:
        """Backward-compatible property returning all rules as a list."""
        with self._lock:
            return list(self.rules_by_id.values())

    @rules.setter
    def rules(self, value: List[dict]):
        """Backward-compatible setter that rebuilds indexes."""
        with self._lock:
            self.rules_by_id = {r.get('id'): r for r in value if r.get('id')}
            self._rebuild_camera_index()

    def _rebuild_camera_index(self):
        """Rebuild the per-camera rule index. Must be called under _lock."""
        self.rules_by_camera.clear()
        for rule in self.rules_by_id.values():
            cam_id = rule.get('camera_id')
            if cam_id:
                self.rules_by_camera.setdefault(cam_id, []).append(rule)

    def add_rule(self, rule: dict):
        """Add a rule and update indexes."""
        with self._lock:
            rule_id = rule.get('id')
            if rule_id:
                self.rules_by_id[rule_id] = rule
                self._rebuild_camera_index()

    def update_rule(self, rule: dict):
        """Update an existing rule and rebuild indexes."""
        with self._lock:
            rule_id = rule.get('id')
            if rule_id and rule_id in self.rules_by_id:
                self.rules_by_id[rule_id] = rule
                self._rebuild_camera_index()

    def delete_rule(self, rule_id: str):
        """Delete a rule by ID and rebuild indexes."""
        with self._lock:
            if rule_id in self.rules_by_id:
                del self.rules_by_id[rule_id]
                self._rebuild_camera_index()

    def _get_classes_for_category_cached(self, category: str) -> List[str]:
        """Get classes for a category with caching."""
        if category not in self._category_cache:
            self._category_cache[category] = [
                cls.lower() for cls in get_classes_for_category(category)
            ]
        return self._category_cache[category]

    def load_initial_rules(self) -> bool:
        """Fetch initial rules from backend."""
        try:
            response = self._http_session.get(f"{self.backend_url}/api/rules", timeout=10)
            response.raise_for_status()
            self.rules = response.json()
            logger.info(f"Loaded initial rules: {len(self.rules_by_id)} active")
            return True
        except requests.RequestException as e:
            logger.error(f"Error loading initial rules: {e}")
            return False

    def check_rules(self, detected_objects: List[Dict[str, Any]], camera_id: str) -> List[Dict[str, Any]]:
        """Check whether detected objects match active rules for a specific camera."""
        current_time = datetime.now().time()
        triggered_rules = []

        with self._lock:
            camera_rules = self.rules_by_camera.get(camera_id, [])

        for rule in camera_rules:
            if not rule.get('is_active', True):
                continue

            time_start = dt_time.fromisoformat(rule.get('time_start', '00:00:00'))
            time_end = dt_time.fromisoformat(rule.get('time_end', '23:59:59'))

            if not (time_start <= current_time <= time_end):
                continue

            target_category = rule.get('object_category', '').lower()
            if not target_category:
                continue

            target_classes_lower = self._get_classes_for_category_cached(target_category)

            min_confidence = rule.get('min_confidence', 0.5)
            min_objects = rule.get('min_objects', 1)

            matching_objects = []
            for obj in detected_objects:
                if (obj['class_name'].lower() in target_classes_lower and
                    obj['confidence'] >= min_confidence):
                    matching_objects.append(obj)

            if len(matching_objects) >= min_objects:
                triggered_rules.append({
                    'rule': rule,
                    'detected_object': matching_objects[0],
                    'matching_objects': matching_objects,
                    'matching_objects_count': len(matching_objects)
                })

        return triggered_rules


class WebSocketManager:
    """Class for backend WebSocket connection management."""

    def __init__(self, backend_url: str, rule_checker: 'RuleChecker'):
        self.backend_url = backend_url
        self.rule_checker = rule_checker
        self.sio = socketio.Client()
        self.connected = False

        self.sio.on('connect', self.on_connect)
        self.sio.on('disconnect', self.on_disconnect)
        self.sio.on('rule_update', self.on_rule_update)

    def on_connect(self):
        """Handle server connection."""
        self.connected = True
        logger.info("Connected to backend via WebSocket/Socket.IO")

    def on_disconnect(self):
        """Handle server disconnect."""
        self.connected = False
        logger.warning("Disconnected from backend WebSocket")

    def on_rule_update(self, data):
        """Handle rule updates using indexed operations."""
        try:
            action = data.get('action')
            rule = data.get('rule')

            logger.info(f"Received rule update: {action} - {rule.get('name', 'Unknown')}")

            if action == 'create':
                self.rule_checker.add_rule(rule)
                logger.info(f"Added new rule: {rule.get('name')}")

            elif action == 'update':
                self.rule_checker.update_rule(rule)
                logger.info(f"Updated rule: {rule.get('name')}")

            elif action == 'delete':
                rule_id = rule.get('id')
                self.rule_checker.delete_rule(rule_id)
                logger.info(f"Deleted rule: {rule.get('name', f'ID: {rule_id}')}")

        except Exception as e:
            logger.error(f"Error while processing rule update: {e}")

    def connect(self):
        """Connect to backend."""
        try:
            websocket_url = self.backend_url.replace('http://', 'ws://').replace('https://', 'wss://')
            logger.info(f"Attempting connection to backend via Socket.IO: {websocket_url}")
            self.sio.connect(websocket_url, transports=['polling', 'websocket'])
            logger.info(f"Connected to backend via Socket.IO: {websocket_url}")
        except Exception as e:
            logger.error(f"Socket.IO connection error: {e}")
            logger.info("Fallback: using polling transport")

    def disconnect(self):
        """Disconnect from backend."""
        if self.sio.connected:
            self.sio.disconnect()
            logger.info("Disconnected from backend WebSocket")


class EventNotifier:
    """Class for sending event notifications asynchronously via a background thread."""

    def __init__(self, backend_url: str, max_retries: int = 3):
        self.backend_url = backend_url
        self.max_retries = max_retries

        self.session = requests.Session()
        adapter = HTTPAdapter(pool_connections=2, pool_maxsize=5)
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)

        self._queue = queue.Queue(maxsize=50)
        self._shutdown = False
        self._worker = Thread(target=self._worker_loop, daemon=True, name="NotifierWorker")
        self._worker.start()

    def send_notification(self, rule: Dict[str, Any], detected_object: Dict[str, Any],
                         camera_id: str, frame: Optional[np.ndarray] = None,
                         matching_objects_count: int = 1) -> bool:
        """Enqueue event notification for async sending. Returns immediately."""
        event_data = {
            'object_class': detected_object['class_name'],
            'camera_id': camera_id,
            'details': {
                'rule_id': rule.get('id'),
                'rule_name': rule.get('name'),
                'confidence': detected_object['confidence'],
                'bbox': detected_object['bbox'],
                'matching_objects_count': matching_objects_count
            }
        }

        if frame is not None:
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
            frame_base64 = base64.b64encode(buffer).decode('utf-8')
            event_data['details']['frame'] = frame_base64

        try:
            self._queue.put_nowait(event_data)
            logger.debug(f"Notification enqueued: {detected_object['class_name']} in {camera_id}")
            return True
        except queue.Full:
            logger.warning("Notification queue full, dropping oldest notification")
            try:
                self._queue.get_nowait()
                self._queue.put_nowait(event_data)
                return True
            except queue.Empty:
                return False

    def _worker_loop(self):
        """Background worker that sends notifications from the queue."""
        while not self._shutdown:
            try:
                event_data = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue

            self._send_with_retries(event_data)
            self._queue.task_done()

    def _send_with_retries(self, event_data: dict):
        """Send a single notification with retries."""
        for attempt in range(self.max_retries):
            try:
                response = self.session.post(
                    f"{self.backend_url}/api/notify",
                    json=event_data,
                    timeout=10
                )
                response.raise_for_status()
                logger.info(f"Notification sent: {event_data['object_class']} in {event_data['camera_id']}")
                return
            except requests.RequestException as e:
                if attempt < self.max_retries - 1:
                    wait_time = 2 ** attempt
                    logger.warning(f"Send error (attempt {attempt+1}/{self.max_retries}): {e}. Retry in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    logger.error(f"Failed to send notification after {self.max_retries} attempts: {e}")

    def shutdown(self):
        """Gracefully shutdown the notifier worker."""
        self._shutdown = True
        self._worker.join(timeout=5)
        self.session.close()
        logger.info("EventNotifier shut down")


class FrameManager:
    """Manage frame persistence with limits."""

    def __init__(self, output_dir: str = "annotated_frames", max_files: int = 100):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.max_files = max_files

    def save_frame(self, frame: np.ndarray, prefix: str = "frame") -> Optional[str]:
        """Save frame with automatic old-file cleanup."""
        self._cleanup_old_files()

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = self.output_dir / f"{prefix}_{timestamp}.jpg"

        try:
            cv2.imwrite(str(filename), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
            logger.debug(f"Saved frame: {filename}")
            return str(filename)
        except Exception as e:
            logger.error(f"Frame save error: {e}")
            return None

    def _cleanup_old_files(self):
        """Delete oldest files when limit is exceeded."""
        files = sorted(self.output_dir.glob("*.jpg"), key=lambda p: p.stat().st_mtime)
        while len(files) >= self.max_files:
            oldest = files.pop(0)
            try:
                oldest.unlink()
                logger.debug(f"Removed old file: {oldest}")
            except Exception as e:
                logger.error(f"File delete error {oldest}: {e}")


def point_in_polygon(point: tuple, polygon: List[Dict[str, float]]) -> bool:
    """
    Check whether point is inside polygon using ray-casting algorithm.

    Args:
        point: Tuple (x, y) - point coordinates
        polygon: polygon points list [{'x': float, 'y': float}, ...]

    Returns:
        bool: True when point is inside polygon
    """
    x, y = point
    n = len(polygon)
    inside = False

    p1x, p1y = polygon[0]['x'], polygon[0]['y']
    for i in range(1, n + 1):
        p2x, p2y = polygon[i % n]['x'], polygon[i % n]['y']
        if (p1y <= y < p2y) or (p2y <= y < p1y):
            if x < p1x + (p2x - p1x) * (y - p1y) / (p2y - p1y):
                inside = not inside
        p1x, p1y = p2x, p2y

    return inside


class AIProcessor:
    """Main AI processor class."""

    def __init__(self):
        self.backend_url = os.getenv('BACKEND_URL', 'http://localhost:8000')
        self.camera_id = os.getenv('CAMERA_ID', 'main-camera')
        model_filename = os.getenv('YOLO_MODEL_PATH', 'yolov8n.pt')
        self.model_path = f'/app/models/{model_filename}' if os.path.exists(f'/app/models/{model_filename}') else model_filename

        self.detection_confidence = float(os.getenv('DETECTION_CONFIDENCE', 0.5))
        self.ignored_classes = [
            cls.strip().lower() for cls in os.getenv('IGNORED_CLASSES', 'broccoli').split(',')
        ]

        self.notification_cooldown = int(os.getenv('NOTIFICATION_COOLDOWN', 30))
        self.last_notification_times = {}
        self.notification_lock = Lock()

        self.draw_bounding_boxes = os.getenv('DRAW_BOUNDING_BOXES', 'true').lower() == 'true'
        self.save_annotated_frames = os.getenv('SAVE_ANNOTATED_FRAMES', 'false').lower() == 'true'

        self.max_reconnect_attempts = int(os.getenv('MAX_RECONNECT_ATTEMPTS', 10))
        self.reconnect_delay = int(os.getenv('RECONNECT_DELAY', 5))

        self.detection_frame_interval = int(os.getenv('DETECTION_FRAME_INTERVAL', 3))
        self.target_fps = int(os.getenv('TARGET_FPS', 10))
        self.min_sleep = int(os.getenv('MIN_SLEEP_MS', 5)) / 1000.0

        self.motion_frame_count = 0
        self._last_detections = []
        self._cached_zone_polygons = []

        self.camera_url = None
        self.camera_name = None
        self.camera_config = None

        self.http_session = requests.Session()
        http_adapter = HTTPAdapter(pool_connections=2, pool_maxsize=5)
        self.http_session.mount('http://', http_adapter)
        self.http_session.mount('https://', http_adapter)

        self.motion_detector = MotionDetector(min_area=2000)
        self.object_detector = ObjectDetector(self.model_path)
        self.rule_checker = RuleChecker(self.backend_url, self.http_session)
        self.websocket_manager = WebSocketManager(self.backend_url, self.rule_checker)
        self.event_notifier = EventNotifier(self.backend_url)
        self.frame_manager = FrameManager() if self.save_annotated_frames else None
        self.performance_monitor = PerformanceMonitor()

        self.video_stream = None
        self.running = False
        self.frames_processed = 0
        self.last_stats_time = time.time()
        self.last_camera_check_time = 0
        self.camera_check_interval = 30

    def load_camera_config(self) -> bool:
        """Fetch camera configuration from backend."""
        try:
            response = self.http_session.get(f"{self.backend_url}/api/cameras/{self.camera_id}", timeout=10)
            response.raise_for_status()
            camera_config = response.json()

            if not camera_config.get('is_active', False):
                logger.error(f"Camera {self.camera_id} is inactive")
                return False

            self.camera_url = camera_config['url']
            self.camera_name = camera_config['name']
            self.camera_config = camera_config

            detection_zones = camera_config.get('detection_zones') or []

            logger.info(f"=== AI Processor configuration for camera: {self.camera_name} ===")
            logger.info(f"Camera ID: {self.camera_id}")
            logger.info(f"Camera URL: {self.camera_url}")
            logger.info(f"Backend: {self.backend_url}")
            logger.info(f"Detection zones: {len(detection_zones)} configured")
            logger.info(f"Ignored classes: {self.ignored_classes}")
            logger.info(f"Confidence threshold: {self.detection_confidence}")
            logger.info(f"Notification cooldown: {self.notification_cooldown}s")

            self._precompute_zone_polygons()

            return True

        except requests.RequestException as e:
            logger.error(f"Error fetching camera configuration {self.camera_id}: {e}")
            return False
        except KeyError as e:
            logger.error(f"Invalid camera configuration {self.camera_id}: missing field {e}")
            return False

    def connect_to_camera(self) -> bool:
        """Connect to camera and start reader thread."""
        if not self.camera_url:
            logger.error("Camera configuration is not loaded")
            return False

        try:
            logger.info(f"Attempting connection to camera '{self.camera_name}' ({self.camera_id}): {self.camera_url}")

            self.video_stream = VideoStream(
                src=self.camera_url,
                name=f"Camera-{self.camera_id}"
            ).start()

            time.sleep(0.5)

            if not self.video_stream.is_opened():
                logger.error(f"Could not connect to camera '{self.camera_name}'")
                return False

            ret, frame = self.video_stream.read()
            if not ret or frame is None:
                logger.error(f"Connected to camera '{self.camera_name}', but frame could not be read")
                self.video_stream.release()
                return False

            logger.info(f"Connected to camera '{self.camera_name}' successfully")
            logger.info(f"Frame resolution: {frame.shape[1]}x{frame.shape[0]}")
            return True

        except Exception as e:
            logger.error(f"Camera connection error '{self.camera_name}': {e}")
            return False

    def _can_send_notification(self, rule_id: Any) -> bool:
        """Thread-safe cooldown check."""
        with self.notification_lock:
            current_time = time.time()
            last_time = self.last_notification_times.get(rule_id, 0)
            return (current_time - last_time) > self.notification_cooldown

    def _update_notification_time(self, rule_id: Any):
        """Thread-safe notification time update."""
        with self.notification_lock:
            self.last_notification_times[rule_id] = time.time()

    def process_frame(self, frame: np.ndarray) -> None:
        """Process a single frame (runs YOLO inference and caches results)."""
        detected_objects = self.object_detector.detect_objects(
            frame, confidence=self.detection_confidence
        )

        self._last_detections = detected_objects

        filtered_objects = [
            obj for obj in detected_objects
            if obj['class_name'].lower() not in self.ignored_classes
        ]

        if not filtered_objects:
            return

        zone_filtered_objects = self.filter_objects_by_detection_zones(filtered_objects, frame.shape)

        if not zone_filtered_objects:
            return

        logger.info(f"Detected in configured zones: {[obj['class_name'] for obj in zone_filtered_objects]}")

        triggered_rules = self.rule_checker.check_rules(zone_filtered_objects, self.camera_id)

        if not triggered_rules:
            return

        frame_to_send = frame
        if self.draw_bounding_boxes:
            all_matching_objects = []
            seen_objects = set()

            for trigger in triggered_rules:
                for obj in trigger['matching_objects']:
                    obj_key = tuple(obj['bbox'])
                    if obj_key not in seen_objects:
                        seen_objects.add(obj_key)
                        all_matching_objects.append(obj)

            frame_to_send = self.object_detector.draw_detections(
                frame, all_matching_objects, []
            )

            if self.save_annotated_frames and self.frame_manager:
                self.frame_manager.save_frame(frame_to_send, prefix="annotated")

        for trigger in triggered_rules:
            rule_id = trigger['rule'].get('id')
            if not rule_id:
                logger.warning("Rule without ID, skipping")
                continue

            if self._can_send_notification(rule_id):
                matching_count = trigger.get('matching_objects_count', 1)
                logger.info(f"Sending notification for rule: {trigger['rule'].get('name')} (detected {matching_count} objects)")

                self._update_notification_time(rule_id)
                self.event_notifier.send_notification(
                    trigger['rule'],
                    trigger['detected_object'],
                    self.camera_id,
                    frame_to_send,
                    matching_count
                )
            else:
                logger.debug(f"Cooldown active for rule: {trigger['rule'].get('name')}")

    def process_frame_cached(self, frame: np.ndarray) -> None:
        """Process a frame using cached YOLO detections (skips inference)."""
        if not self._last_detections:
            return

        filtered_objects = [
            obj for obj in self._last_detections
            if obj['class_name'].lower() not in self.ignored_classes
        ]

        if not filtered_objects:
            return

        zone_filtered_objects = self.filter_objects_by_detection_zones(filtered_objects, frame.shape)

        if not zone_filtered_objects:
            return

        triggered_rules = self.rule_checker.check_rules(zone_filtered_objects, self.camera_id)

        if not triggered_rules:
            return

        frame_to_send = frame
        if self.draw_bounding_boxes:
            all_matching_objects = []
            seen_objects = set()

            for trigger in triggered_rules:
                for obj in trigger['matching_objects']:
                    obj_key = tuple(obj['bbox'])
                    if obj_key not in seen_objects:
                        seen_objects.add(obj_key)
                        all_matching_objects.append(obj)

            frame_to_send = self.object_detector.draw_detections(
                frame, all_matching_objects, []
            )

            if self.save_annotated_frames and self.frame_manager:
                self.frame_manager.save_frame(frame_to_send, prefix="annotated")

        for trigger in triggered_rules:
            rule_id = trigger['rule'].get('id')
            if not rule_id:
                continue

            if self._can_send_notification(rule_id):
                matching_count = trigger.get('matching_objects_count', 1)
                logger.info(f"Sending notification for rule: {trigger['rule'].get('name')} (detected {matching_count} objects)")

                self._update_notification_time(rule_id)
                self.event_notifier.send_notification(
                    trigger['rule'],
                    trigger['detected_object'],
                    self.camera_id,
                    frame_to_send,
                    matching_count
                )

    def _check_camera_active(self) -> bool:
        """Check whether the camera is still active in the database."""
        try:
            response = self.http_session.get(f"{self.backend_url}/api/cameras/{self.camera_id}", timeout=5)
            response.raise_for_status()
            camera_config = response.json()
            return camera_config.get('is_active', False)
        except requests.RequestException as e:
            logger.warning(f"Error while checking camera status {self.camera_id}: {e}")
            return True

    def _precompute_zone_polygons(self):
        """Precompute numpy polygon arrays from camera detection zones."""
        self._cached_zone_polygons = []
        detection_zones = (self.camera_config or {}).get('detection_zones') or []

        for zone in detection_zones:
            zone_points = zone.get('points', [])
            if len(zone_points) >= 3:
                poly = np.array(
                    [[int(p['x'] * 10000), int(p['y'] * 10000)] for p in zone_points],
                    dtype=np.int32
                )
                self._cached_zone_polygons.append(poly)

        logger.info(f"Precomputed {len(self._cached_zone_polygons)} zone polygons")

    def filter_objects_by_detection_zones(self, detected_objects: List[Dict[str, Any]], frame_shape: tuple) -> List[Dict[str, Any]]:
        """Filter detected objects based on precomputed detection zone polygons using cv2.pointPolygonTest."""
        if not self._cached_zone_polygons:
            return detected_objects

        filtered_objects = []
        frame_height, frame_width = frame_shape[:2]

        for obj in detected_objects:
            bbox = obj['bbox']
            x1, y1, x2, y2 = bbox

            center_x = ((x1 + x2) / 2) / frame_width * 10000
            center_y = ((y1 + y2) / 2) / frame_height * 10000

            point = (center_x, center_y)

            for poly in self._cached_zone_polygons:
                if cv2.pointPolygonTest(poly.reshape(-1, 1, 2).astype(np.float32), point, False) >= 0:
                    filtered_objects.append(obj)
                    break

        return filtered_objects

    def _log_performance_stats(self):
        """Log performance stats every 30 seconds."""
        current_time = time.time()
        if current_time - self.last_stats_time >= 30:
            fps = self.performance_monitor.get_fps()
            avg_time = self.performance_monitor.get_avg_processing_time()
            logger.info(f"Stats: FPS={fps:.1f}, Avg={avg_time:.1f}ms, Frames={self.frames_processed}")
            self.last_stats_time = current_time

    def run(self) -> None:
        """Main processor loop."""
        logger.info("Starting AI Processor...")

        logger.info(f"Loading camera configuration: {self.camera_id}")
        if not self.load_camera_config():
            logger.error("Failed to load camera configuration. Exiting.")
            return

        reconnect_attempts = 0
        while reconnect_attempts < self.max_reconnect_attempts:
            if self.connect_to_camera():
                break
            reconnect_attempts += 1
            if reconnect_attempts < self.max_reconnect_attempts:
                logger.warning(f"Attempt {reconnect_attempts}/{self.max_reconnect_attempts} failed. Retrying in {self.reconnect_delay}s...")
                time.sleep(self.reconnect_delay)
        else:
            logger.error("Could not connect to camera. Exiting.")
            return

        if not self.rule_checker.load_initial_rules():
            logger.warning("Could not fetch initial rules from backend. Continuing without rules...")

        try:
            self.websocket_manager.connect()
            logger.info("Connected to backend WebSocket for rule updates")
        except Exception as e:
            logger.warning(f"Failed to connect to WebSocket: {e}. Rules will remain static.")

        self.running = True
        target_interval = 1.0 / self.target_fps

        try:
            logger.info(f"Starting frame processing for camera '{self.camera_name}'...")
            logger.info(f"Target FPS: {self.target_fps}, Frame skip interval: {self.detection_frame_interval}")

            while self.running:
                loop_start = time.time()

                current_time = loop_start
                if current_time - self.last_camera_check_time >= self.camera_check_interval:
                    self.last_camera_check_time = current_time
                    if not self._check_camera_active():
                        logger.warning(f"Camera {self.camera_id} was deactivated. Stopping processing...")
                        self.running = False
                        break

                if not self.video_stream.is_opened():
                    logger.warning(f"Lost connection to camera '{self.camera_name}'. Attempting reconnect...")
                    if self.video_stream:
                        self.video_stream.release()

                    if not self.connect_to_camera():
                        logger.error("Reconnect failed. Waiting 10s...")
                        time.sleep(10)
                    continue

                ret, frame = self.video_stream.read()
                if not ret or frame is None:
                    logger.debug("No frame available, waiting...")
                    time.sleep(self.min_sleep)
                    continue

                self.performance_monitor.update()

                if self.motion_detector.detect_motion(frame):
                    self.motion_frame_count += 1
                    logger.debug(f"Motion detected on camera '{self.camera_name}'")

                    if self.motion_frame_count % self.detection_frame_interval == 1 or self.detection_frame_interval <= 1:
                        self.process_frame(frame)
                    else:
                        self.process_frame_cached(frame)
                else:
                    self.motion_frame_count = 0
                    self._last_detections = []

                self.frames_processed += 1
                self._log_performance_stats()

                elapsed = time.time() - loop_start
                sleep_time = max(self.min_sleep, target_interval - elapsed)
                time.sleep(sleep_time)

        except KeyboardInterrupt:
            logger.info("Received interrupt signal (Ctrl+C)")
        except Exception as e:
            logger.error(f"Unexpected error: {e}", exc_info=True)
        finally:
            self.cleanup()

    def cleanup(self) -> None:
        """Cleanup resources."""
        self.running = False
        if self.video_stream:
            self.video_stream.release()
        if hasattr(self, 'websocket_manager'):
            self.websocket_manager.disconnect()
        if hasattr(self, 'event_notifier'):
            self.event_notifier.shutdown()
        if hasattr(self, 'http_session'):
            self.http_session.close()
        cv2.destroyAllWindows()
        logger.info("AI Processor stopped successfully")


def main():
    """Main function."""
    processor = AIProcessor()
    processor.run()


class TestProcessor:
    """Test helper class for detection-zone functions."""

    @staticmethod
    def filter_objects_by_detection_zones(detected_objects: List[Dict[str, Any]], frame_shape: tuple, detection_zones: List[Dict]) -> List[Dict[str, Any]]:
        """Filter detected objects based on configured detection zones."""
        if not detection_zones:
            return detected_objects

        filtered_objects = []
        frame_height, frame_width = frame_shape

        for obj in detected_objects:
            bbox = obj['bbox']
            x1, y1, x2, y2 = bbox

            center_x = (x1 + x2) / 2
            center_y = (y1 + y2) / 2

            normalized_center_x = center_x / frame_width
            normalized_center_y = center_y / frame_height

            center_point = (normalized_center_x, normalized_center_y)

            for zone in detection_zones:
                zone_points = zone.get('points', [])
                if len(zone_points) >= 3:
                    if point_in_polygon(center_point, zone_points):
                        filtered_objects.append(obj)
                        break

        return filtered_objects


def test_point_in_polygon():
    """Simple test for point_in_polygon."""
    processor = TestProcessor()

    square = [
        {'x': 0.0, 'y': 0.0},
        {'x': 1.0, 'y': 0.0},
        {'x': 1.0, 'y': 1.0},
        {'x': 0.0, 'y': 1.0}
    ]

    test_cases = [
        ((0.5, 0.5), True),
        ((0.0, 0.0), True),
        ((1.5, 0.5), False),
        ((-0.5, 0.5), False),
        ((0.5, 1.5), False),
        ((0.5, -0.5), False),
    ]

    print("Testing point_in_polygon:")
    for pt, expected in test_cases:
        result = point_in_polygon(pt, square)
        status = "✓" if result == expected else "✗"
        print(f"  Point {pt}: expected {expected}, got {result} {status}")

    detection_zones = [
        {
            'points': [
                {'x': 0.1, 'y': 0.1},
                {'x': 0.9, 'y': 0.1},
                {'x': 0.9, 'y': 0.9},
                {'x': 0.1, 'y': 0.9}
            ]
        }
    ]

    detected_objects = [
        {
            'class_name': 'person',
            'confidence': 0.8,
            'bbox': [20, 20, 30, 30]
        },
        {
            'class_name': 'car',
            'confidence': 0.7,
            'bbox': [5, 5, 8, 8]
        },
        {
            'class_name': 'dog',
            'confidence': 0.6,
            'bbox': [80, 80, 90, 90]
        }
    ]

    filtered = processor.filter_objects_by_detection_zones(detected_objects, (100, 100), detection_zones)

    print(f"\nDetection-zone filtering test:")
    print(f"  Detected objects: {len(detected_objects)}")
    print(f"  After zone filtering: {len(filtered)}")
    print(f"  Expected: 2 objects (person, dog), got: {len(filtered)} {'✓' if len(filtered) == 2 else '✗'}")

    if len(filtered) != 2:
        print("  Details:")
        for obj in detected_objects:
            bbox = obj['bbox']
            center_x = (bbox[0] + bbox[2]) / 2 / 100
            center_y = (bbox[1] + bbox[3]) / 2 / 100
            print(f"    {obj['class_name']}: center ({center_x:.3f}, {center_y:.3f}) - {'✓' if obj in filtered else '✗'}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_point_in_polygon()
    else:
        main()
