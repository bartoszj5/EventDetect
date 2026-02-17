#!/usr/bin/env python3
"""
AI Scheduler service.
Creates and manages one AI Processor container per active camera.
"""

import os
import time
import logging
import docker
import socketio
import socket
from typing import List, Dict, Any
from dotenv import load_dotenv

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from datetime import datetime

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "Missing required environment variable: DATABASE_URL. "
        "Set it before starting ai_scheduler."
    )

Base = declarative_base()

class Camera(Base):
    """Minimal camera model used by the scheduler."""
    __tablename__ = "cameras"

    camera_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    model = Column(String, nullable=False, default="yolov8n.pt")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_active_cameras(db: Session):
    """Return all active cameras."""
    return db.query(Camera).filter(Camera.is_active == True).all()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class AIScheduler:
    """Scheduler for automatic AI Processor container management."""

    def __init__(self):
        try:
            self.docker_client = docker.from_env()
            logger.info("Connected to Docker daemon")
        except Exception as e:
            logger.error(f"Docker connection error: {e}")
            raise

        self.check_interval = int(os.getenv('SCHEDULER_CHECK_INTERVAL', 30))
        self.image_name = os.getenv('AI_PROCESSOR_IMAGE', 'projekt-inzynierka-ai_processor')
        self.backend_url = os.getenv('BACKEND_URL', 'http://backend:8000')
        self.yolo_model_path = os.getenv('YOLO_MODEL_PATH', 'yolov8n.pt')
        self.target_network_name = self._resolve_target_network_name()

        self.active_containers: Dict[str, Any] = {}

        self.sio = socketio.Client()
        self.setup_websocket_handlers()

        logger.info("=== AI Scheduler initialized ===")
        logger.info(f"Check interval: {self.check_interval}s")
        logger.info(f"AI Processor image: {self.image_name}")
        logger.info(f"Target Docker network: {self.target_network_name}")

    def _resolve_target_network_name(self) -> str:
        """Resolve Docker network used by spawned AI Processor containers."""
        configured_network = os.getenv('AI_DOCKER_NETWORK')
        if configured_network:
            return configured_network

        try:
            current_container_id = socket.gethostname()
            current_container = self.docker_client.containers.get(current_container_id)
            networks = list(
                current_container.attrs.get('NetworkSettings', {}).get('Networks', {}).keys()
            )
            if networks:
                return networks[0]
        except Exception as e:
            logger.warning(f"Could not auto-detect scheduler network: {e}")

        logger.warning("Falling back to default Docker bridge network")
        return 'bridge'

    def setup_websocket_handlers(self):
        """Configure WebSocket event handlers."""

        @self.sio.event
        def connect():
            logger.info("Scheduler connected to backend WebSocket")

        @self.sio.event
        def disconnect():
            logger.info("Scheduler disconnected from backend WebSocket")

        @self.sio.event
        def camera_status_update(data):
            """Handle camera status updates from WebSocket."""
            logger.info(f"Received camera update via WebSocket: {data}")
            camera_id = data.get('camera_id')
            model = data.get('model')
            is_active = data.get('is_active')

            if not camera_id:
                return

            container_name = f"eventdetect_ai_{camera_id}"

            if is_active is not None:
                try:
                    container = self.docker_client.containers.get(container_name)
                    if not is_active:
                        logger.info(f"Immediate camera deactivation {camera_id}")
                        self.stop_ai_processor_container(camera_id)
                except Exception as e:
                    if is_active:
                        logger.info(f"Immediate camera activation {camera_id}")
                        try:
                            db = SessionLocal()
                            camera = db.query(Camera).filter(Camera.camera_id == camera_id).first()
                            db.close()
                            if camera:
                                self.create_ai_processor_container(camera)
                        except Exception as db_e:
                            logger.error(f"Error while activating camera {camera_id}: {db_e}")

            if model:
                try:
                    container = self.docker_client.containers.get(container_name)
                    current_model = container.labels.get('camera-model')

                    if current_model != model:
                        logger.info(f"Immediate model change for camera {camera_id}: {current_model} -> {model}")
                        self.restart_container_for_camera(camera_id, model)
                    else:
                        logger.debug(f"Camera model {camera_id} did not change ({model})")
                except Exception as e:
                    logger.debug(f"Container {container_name} does not exist or failed: {e}")

    def restart_container_for_camera(self, camera_id: str, new_model: str):
        """Restart camera container with a new model."""
        container_name = f"eventdetect_ai_{camera_id}"

        try:
            old_container = self.docker_client.containers.get(container_name)
            old_container.remove(force=True)
            logger.info(f"Removed old container {container_name}")
        except Exception as e:
            logger.warning(f"Failed to remove container {container_name}: {e}")

        try:
            db = SessionLocal()
            camera = db.query(Camera).filter(Camera.camera_id == camera_id).first()
            db.close()

            if camera:
                self.create_ai_processor_container(camera)
                logger.info(f"Container for camera {camera_id} was restarted with model {new_model}")
            else:
                logger.error(f"Camera not found {camera_id} in database")
        except Exception as e:
            logger.error(f"Error while restarting container for camera {camera_id}: {e}")

    def get_active_cameras_from_db(self) -> List[Camera]:
        """Fetch active cameras from database."""
        try:
            db = SessionLocal()
            cameras = get_active_cameras(db)
            db.close()
            return cameras
        except Exception as e:
            logger.error(f"Error while fetching cameras from DB: {e}")
            return []

    def get_running_containers(self) -> Dict[str, Any]:
        """Fetch running AI Processor containers."""
        containers = {}
        try:
            all_containers = self.docker_client.containers.list()
            logger.info(f"Found {len(all_containers)} running containers total")
            for container in all_containers:
                logger.info(f"Checking container: {container.name}")
                prefix = 'eventdetect_ai_'
                if container.name.startswith(prefix) and 'scheduler' not in container.name:
                    camera_id = container.name[len(prefix):]
                    if camera_id:
                        containers[camera_id] = container
                        logger.info(f"Found running container for camera: {camera_id}")
                    else:
                        logger.info(f"Container {container.name} has empty camera_id suffix")
        except Exception as e:
            logger.error(f"Error while fetching container list: {e}")

        logger.info(f"Returning {len(containers)} AI Processor containers")
        return containers

    def create_ai_processor_container(self, camera: Camera) -> bool:
        """Create AI Processor container for a specific camera."""
        container_name = f"eventdetect_ai_{camera.camera_id}"

        try:
            existing_containers = self.docker_client.containers.list(all=True, filters={'name': container_name})
            if existing_containers:
                container = existing_containers[0]
                if container.status == 'running':
                    logger.info(f"Container {container_name} is already running")
                    return True
                else:
                    logger.info(f"Starting existing container {container_name}")
                    container.start()
                    return True

            env_vars = [
                f"CAMERA_ID={camera.camera_id}",
                f"CAMERA_URL={camera.url}",
                f"BACKEND_URL={self.backend_url}",
                f"YOLO_MODEL_PATH={camera.model}",
                "DETECTION_CONFIDENCE=0.5",
                "IGNORED_CLASSES=broccoli",
                "NOTIFICATION_COOLDOWN=30",
                "DRAW_BOUNDING_BOXES=true",
                "SAVE_ANNOTATED_FRAMES=false",
                "MAX_RECONNECT_ATTEMPTS=10",
                "RECONNECT_DELAY=5",
                f"TARGET_FPS={os.getenv('TARGET_FPS', '10')}",
                f"MIN_SLEEP_MS={os.getenv('MIN_SLEEP_MS', '5')}",
                f"DETECTION_FRAME_INTERVAL={os.getenv('DETECTION_FRAME_INTERVAL', '3')}",
                f"DETECTION_RESOLUTION={os.getenv('DETECTION_RESOLUTION', '640')}",
                f"USE_ONNX={os.getenv('USE_ONNX', 'true')}",
            ]

            container_config = {
                'image': self.image_name,
                'name': container_name,
                'environment': env_vars,
                'network': self.target_network_name,
                'restart_policy': {'Name': 'unless-stopped'},
                'labels': {
                    'managed-by': 'ai-scheduler',
                    'camera-id': camera.camera_id,
                    'camera-name': camera.name,
                    'camera-model': camera.model
                },
                'volumes': ['yolo_models:/app/models']
            }

            logger.info(f"Creating AI Processor container for camera '{camera.name}' ({camera.camera_id})")
            container = self.docker_client.containers.run(**container_config, detach=True)

            logger.info(f"Created and started container {container_name} (ID: {container.short_id})")
            return True

        except Exception as e:
            logger.error(f"Error while creating container {container_name}: {e}")
            return False

    def stop_ai_processor_container(self, camera_id: str) -> bool:
        """Stop AI Processor container for a specific camera."""
        container_name = f"eventdetect_ai_{camera_id}"

        try:
            containers = self.docker_client.containers.list(all=True, filters={'name': container_name})
            if not containers:
                logger.warning(f"Container {container_name} does not exist")
                return True

            container = containers[0]
            if container.status == 'running':
                logger.info(f"Stopping container {container_name}")
                container.stop(timeout=10)
                logger.info(f"Stopped container {container_name}")
            else:
                logger.info(f"Container {container_name} is already stopped")


            return True

        except Exception as e:
            logger.error(f"Error while stopping container {container_name}: {e}")
            return False

    def cleanup_orphaned_containers(self, active_camera_ids: List[str]):
        """Clean AI Processor containers for missing/inactive cameras."""
        try:
            all_containers = self.docker_client.containers.list(all=True)

            for container in all_containers:
                if 'ai_' in container.name and container.labels.get('managed-by') == 'ai-scheduler':
                    parts = container.name.split('_')
                    if len(parts) >= 4 and parts[2] == 'ai':
                        camera_id = '_'.join(parts[3:])

                        if camera_id not in active_camera_ids:
                            logger.info(f"Found orphaned container for inactive camera: {camera_id}")
                            try:
                                if container.status == 'running':
                                    container.stop(timeout=10)
                                container.remove()
                                logger.info(f"Removed orphaned container {container.name}")
                            except Exception as e:
                                logger.error(f"Error while removing orphaned container {container.name}: {e}")

        except Exception as e:
            logger.error(f"Error while cleaning orphaned containers: {e}")

    def run_scheduler_loop(self):
        """Main scheduler loop."""
        logger.info("Starting main scheduler loop")

        try:
            websocket_url = self.backend_url.replace('http://', 'ws://').replace('https://', 'wss://')
            logger.info(f"Connecting to WebSocket: {websocket_url}")
            self.sio.connect(websocket_url)
        except Exception as e:
            logger.error(f"Failed to connect to WebSocket: {e}")

        while True:
            try:
                logger.info("=== SCHEDULER ITERATION START ===")
                active_cameras = self.get_active_cameras_from_db()
                active_camera_ids = [camera.camera_id for camera in active_cameras]

                logger.info(f"Checked cameras: {len(active_cameras)} active")

                logger.info("Calling get_running_containers...")
                running_containers = self.get_running_containers()
                running_camera_ids = list(running_containers.keys())
                logger.info(f"Found running containers: {running_camera_ids}")

                cameras_needing_containers = [
                    camera for camera in active_cameras
                    if camera.camera_id not in running_camera_ids
                ]

                containers_to_stop = [
                    camera_id for camera_id in running_camera_ids
                    if camera_id not in active_camera_ids
                ]

                for camera in cameras_needing_containers:
                    logger.info(f"Creating container for new camera: {camera.name} ({camera.camera_id})")
                    self.create_ai_processor_container(camera)

                for camera_id in containers_to_stop:
                    logger.info(f"Stopping container for inactive camera: {camera_id}")
                    self.stop_ai_processor_container(camera_id)

                containers_needing_restart = []
                for camera in active_cameras:
                    if camera.camera_id in running_camera_ids:
                        container = running_containers[camera.camera_id]
                        current_model = container.labels.get('camera-model')
                        if current_model != camera.model:
                            logger.info(f"Camera model {camera.camera_id} changed: {current_model} -> {camera.model}")
                            containers_needing_restart.append(camera)

                for camera in containers_needing_restart:
                    logger.info(f"Restarting container for camera {camera.name} ({camera.camera_id}) - model change")
                    container_name = f"eventdetect_ai_{camera.camera_id}"
                    try:
                        old_container = self.docker_client.containers.get(container_name)
                        old_container.remove(force=True)
                        logger.info(f"Removed old container {container_name}")
                    except Exception as e:
                        logger.warning(f"Failed to remove container {container_name}: {e}")

                    self.create_ai_processor_container(camera)

                self.cleanup_orphaned_containers(active_camera_ids)

                final_running = len([c for c in active_cameras if c.camera_id in self.get_running_containers()])
                logger.info(f"Status: {final_running}/{len(active_cameras)} AI Processor containers running")

            except Exception as e:
                logger.error(f"Error in main scheduler loop: {e}")

            time.sleep(self.check_interval)

    def cleanup(self):
        """Cleanup resources."""
        try:
            if self.sio.connected:
                self.sio.disconnect()
                logger.info("WebSocket disconnected")
        except:
            pass

        try:
            self.docker_client.close()
        except:
            pass
        logger.info("AI Scheduler stopped")

def main():
    """Main function."""
    scheduler = None
    try:
        scheduler = AIScheduler()
        scheduler.run_scheduler_loop()
    except KeyboardInterrupt:
        logger.info("Received interrupt signal (Ctrl+C)")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
    finally:
        if scheduler:
            scheduler.cleanup()

if __name__ == "__main__":
    main()
