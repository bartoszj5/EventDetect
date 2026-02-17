"""
EventDetect - Backend API
FastAPI application for rules, events, cameras, and notifications.
"""

import logging
import os
import cv2
import base64
import io
from typing import List
import socketio
from fastapi import FastAPI, Depends, HTTPException, status, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session

from database import get_db, create_tables
from models import Rule, Event, NotificationSettings, Camera, User
import crud
import schemas
from email_service import email_service
import security

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()


def get_allowed_cors_origins() -> List[str]:
    configured = os.getenv("CORS_ALLOWED_ORIGINS", "").strip()
    if configured:
        return [origin.strip() for origin in configured.split(",") if origin.strip()]

    if ENVIRONMENT in {"development", "dev", "local", "test"}:
        return ["http://localhost:3000", "http://localhost:5173"]

    return []


ALLOWED_CORS_ORIGINS = get_allowed_cors_origins()

sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins=ALLOWED_CORS_ORIGINS,
    logger=True,
    engineio_logger=True
)

app = FastAPI(
    title="EventDetect API",
    description="API for detection rules, events, cameras, and notifications",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
    allow_headers=["*"],
)

bearer_scheme = HTTPBearer(auto_error=False)

@sio.event
async def connect(sid, environ):
    """Handle Socket.IO client connection."""
    logger.info(f"Socket.IO client connected: {sid}")

@sio.event
async def disconnect(sid):
    """Handle Socket.IO client disconnection."""
    logger.info(f"Socket.IO client disconnected: {sid}")

async def broadcast_event_update(event_data: dict):
    """Broadcast an event update to all connected clients."""
    try:
        await sio.emit('event_update', event_data)
        logger.info("Event update broadcast via WebSocket")
    except Exception as e:
        logger.error(f"Failed to broadcast event update via WebSocket: {e}")

async def broadcast_camera_status_update(camera_data: dict):
    """Broadcast a camera status update to all connected clients."""
    try:
        await sio.emit('camera_status_update', camera_data)
        logger.info("Camera status update broadcast via WebSocket")
    except Exception as e:
        logger.error(f"Failed to broadcast camera status update via WebSocket: {e}")

async def broadcast_rule_update(rule_data: dict, action: str = "update"):
    """Broadcast a rule update to all connected clients."""
    try:
        data = {"action": action, "rule": rule_data}
        await sio.emit('rule_update', data)
        logger.info(f"Rule update broadcast ({action}) via WebSocket")
    except Exception as e:
        logger.error(f"Failed to broadcast rule update via WebSocket: {e}")

async def broadcast_status_update(status_data: dict):
    """Broadcast a system status update to all connected clients."""
    try:
        await sio.emit('status_update', status_data)
        logger.info("System status update broadcast via WebSocket")
    except Exception as e:
        logger.error(f"Failed to broadcast system status update via WebSocket: {e}")

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Authenticate request using Bearer token and return active user."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    username = security.verify_token(credentials.credentials)
    if username is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = crud.get_user_by_username(db, username)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid user",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user

def bootstrap_initial_admin(db: Session) -> None:
    username = os.getenv("INITIAL_ADMIN_USERNAME", "").strip()
    password = os.getenv("INITIAL_ADMIN_PASSWORD", "").strip()

    if bool(username) != bool(password):
        logger.warning(
            "Skipping initial admin bootstrap: set both INITIAL_ADMIN_USERNAME "
            "and INITIAL_ADMIN_PASSWORD, or leave both empty."
        )
        return

    if not username and not password:
        username = "admin"
        password = "admin"
        logger.warning(
            "INITIAL_ADMIN_USERNAME and INITIAL_ADMIN_PASSWORD are empty. "
            "Using default bootstrap credentials admin/admin."
        )

    existing_user = crud.get_user_by_username(db, username)
    if existing_user:
        logger.info(f"Initial admin user '{username}' already exists")
        return

    hashed_password = security.get_password_hash(password)
    crud.create_user(db, username, hashed_password)
    logger.info(f"Bootstrapped initial admin user '{username}'")


@app.on_event("startup")
async def startup_event():
    """Initialize application on startup."""
    create_tables()
    db = next(get_db())
    try:
        bootstrap_initial_admin(db)
    except Exception as e:
        logger.error(f"Error during initial admin bootstrap: {e}")
    finally:
        db.close()

    logger.info("Backend API started")

@app.get("/api/rules", response_model=List[schemas.Rule])
def get_rules(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Return all rules."""
    rules = crud.get_rules(db, skip=skip, limit=limit)
    return rules

@app.get("/api/rules/{rule_id}", response_model=schemas.Rule)
def get_rule(rule_id: int, db: Session = Depends(get_db)):
    """Return a single rule by ID."""
    rule = crud.get_rule(db, rule_id=rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule

@app.post("/api/rules", response_model=schemas.Rule, status_code=status.HTTP_201_CREATED)
async def create_rule(rule: schemas.RuleCreate, db: Session = Depends(get_db)):
    """Create a new rule."""
    try:
        rule_obj = crud.create_rule(db=db, rule=rule)

        rule_data = {
            "id": rule_obj.id,
            "name": rule_obj.name,
            "object_category": rule_obj.object_category,
            "camera_id": rule_obj.camera_id,
            "time_start": rule_obj.time_start.isoformat() if rule_obj.time_start else None,
            "time_end": rule_obj.time_end.isoformat() if rule_obj.time_end else None,
            "min_confidence": rule_obj.min_confidence,
            "min_objects": rule_obj.min_objects,
            "is_active": rule_obj.is_active,
            "created_at": rule_obj.created_at.isoformat() if rule_obj.created_at else None
        }
        await broadcast_rule_update(rule_data, "create")

        return rule_obj
    except Exception as e:
        logger.error(f"Failed to create rule: {e}")
        raise HTTPException(status_code=400, detail="Failed to create rule")

@app.put("/api/rules/{rule_id}", response_model=schemas.Rule)
async def update_rule(
    rule_id: int,
    rule_update: schemas.RuleUpdate | None = Body(default=None),
    db: Session = Depends(get_db),
):
    """Update an existing rule."""
    if rule_update is None:
        # Accept empty update payloads from older/stale clients instead of 422.
        rule_update = schemas.RuleUpdate()

    rule = crud.update_rule(db=db, rule_id=rule_id, rule_update=rule_update)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")

    rule_data = {
        "id": rule.id,
        "name": rule.name,
        "object_category": rule.object_category,
        "camera_id": rule.camera_id,
        "time_start": rule.time_start.isoformat() if rule.time_start else None,
        "time_end": rule.time_end.isoformat() if rule.time_end else None,
        "min_confidence": rule.min_confidence,
        "min_objects": rule.min_objects,
        "is_active": rule.is_active,
        "updated_at": rule.updated_at.isoformat() if rule.updated_at else None
    }
    await broadcast_rule_update(rule_data, "update")

    return rule

@app.delete("/api/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    """Delete a rule."""
    rule = crud.get_rule(db, rule_id=rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")

    success = crud.delete_rule(db=db, rule_id=rule_id)
    if not success:
        raise HTTPException(status_code=404, detail="Rule not found")

    rule_data = {
        "id": rule.id,
        "name": rule.name,
        "object_category": rule.object_category
    }
    await broadcast_rule_update(rule_data, "delete")

@app.get("/api/notification-settings", response_model=schemas.NotificationSettings)
def get_notification_settings(db: Session = Depends(get_db)):
    """Return notification settings."""
    settings = crud.get_notification_settings(db)
    if settings is None:
        default_settings = schemas.NotificationSettingsCreate(
            email=None,
            is_enabled=True,
            discord_webhook_url=None
        )
        settings = crud.create_or_update_notification_settings(db=db, settings=default_settings)
    return settings

@app.post("/api/notification-settings", response_model=schemas.NotificationSettings)
def create_or_update_notification_settings(settings: schemas.NotificationSettingsUpdate, db: Session = Depends(get_db)):
    """Create or update notification settings."""
    return crud.create_or_update_notification_settings(db=db, settings=settings)

@app.post("/api/login", response_model=schemas.Token)
async def login(user_credentials: schemas.UserLogin, db: Session = Depends(get_db)):
    """Authenticate user and return access token."""
    try:
        user = crud.get_user_by_username(db, user_credentials.username)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not security.verify_password(user_credentials.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid username or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="User account is inactive"
            )

        access_token = security.create_access_token(data={"sub": user.username})

        return schemas.Token(access_token=access_token, token_type="bearer")

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Login failed: {e}")
        raise HTTPException(status_code=500, detail="Server error")

@app.get("/api/account", response_model=schemas.AccountProfile)
def get_account_profile(current_user: User = Depends(get_current_user)):
    """Return profile of currently authenticated user."""
    return schemas.AccountProfile(username=current_user.username)

@app.put("/api/account/username", response_model=schemas.UsernameUpdateResponse)
def update_account_username(
    payload: schemas.UsernameUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update authenticated user's username."""
    normalized_username = payload.new_username.strip()
    if not normalized_username:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    if normalized_username == current_user.username:
        raise HTTPException(status_code=400, detail="New username must be different")

    if not security.verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    existing_user = crud.get_user_by_username(db, normalized_username)
    if existing_user and existing_user.id != current_user.id:
        raise HTTPException(status_code=400, detail="Username already exists")

    updated_user = crud.update_user_username(db, current_user, normalized_username)
    access_token = security.create_access_token(data={"sub": updated_user.username})
    return schemas.UsernameUpdateResponse(
        access_token=access_token,
        token_type="bearer",
        username=updated_user.username,
    )

@app.put("/api/account/password", response_model=schemas.MessageResponse)
def update_account_password(
    payload: schemas.PasswordUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update authenticated user's password."""
    if not security.verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid current password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    hashed_password = security.get_password_hash(payload.new_password)
    crud.update_user_password(db, current_user, hashed_password)
    return schemas.MessageResponse(message="Password updated successfully")

@app.get("/api/events", response_model=List[schemas.Event])
def get_events(skip: int = 0, limit: int = 20, db: Session = Depends(get_db)):
    """Return recent events."""
    events = crud.get_events(db, skip=skip, limit=limit)
    return events

@app.get("/api/events/count", response_model=schemas.EventCountResponse)
def get_events_count(db: Session = Depends(get_db)):
    """Return total number of events."""
    total = crud.get_events_count(db)
    return {"total": total}

@app.get("/api/events/{event_id}", response_model=schemas.Event)
def get_event(event_id: int, db: Session = Depends(get_db)):
    """Return a single event by ID."""
    event = crud.get_event(db, event_id=event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

@app.get("/api/cameras", response_model=List[schemas.Camera])
def get_cameras(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Return all cameras."""
    cameras = crud.get_cameras(db, skip=skip, limit=limit)
    return cameras

@app.get("/api/cameras/active", response_model=List[schemas.Camera])
def get_active_cameras(db: Session = Depends(get_db)):
    """Return active cameras."""
    cameras = crud.get_active_cameras(db)
    return cameras

@app.get("/api/cameras/{camera_id}", response_model=schemas.Camera)
def get_camera(camera_id: str, db: Session = Depends(get_db)):
    """Return a camera by camera_id."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera

@app.post("/api/cameras", response_model=schemas.Camera, status_code=status.HTTP_201_CREATED)
async def create_camera(camera: schemas.CameraCreate, db: Session = Depends(get_db)):
    """Create a new camera."""
    try:
        existing_camera = crud.get_camera(db, camera.camera_id)
        if existing_camera:
            raise HTTPException(status_code=400, detail=f"Camera with ID '{camera.camera_id}' already exists")

        camera_obj = crud.create_camera(db=db, camera=camera)

        camera_data = {
            "camera_id": camera_obj.camera_id,
            "name": camera_obj.name,
            "url": camera_obj.url,
            "is_active": camera_obj.is_active,
            "created_at": camera_obj.created_at.isoformat() if camera_obj.created_at else None
        }
        await broadcast_camera_status_update(camera_data)

        return camera_obj
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create camera: {e}")
        raise HTTPException(status_code=400, detail="Failed to create camera")

@app.put("/api/cameras/{camera_id}", response_model=schemas.Camera)
async def update_camera(camera_id: str, camera_update: schemas.CameraUpdate, db: Session = Depends(get_db)):
    """Update an existing camera."""
    camera = crud.update_camera(db=db, camera_id=camera_id, camera_update=camera_update)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    camera_data = {
        "camera_id": camera.camera_id,
        "name": camera.name,
        "url": camera.url,
        "model": camera.model,
        "is_active": camera.is_active,
        "updated_at": camera.updated_at.isoformat() if camera.updated_at else None
    }
    await broadcast_camera_status_update(camera_data)

    return camera

@app.delete("/api/cameras/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
@app.get("/api/cameras/{camera_id}/related-data", response_model=schemas.CameraRelatedData)
async def get_camera_related_data(camera_id: str, db: Session = Depends(get_db)):
    """Check whether a camera has related data before deletion."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    related_data = crud.get_camera_related_data(db, camera_id)
    return schemas.CameraRelatedData(**related_data)

async def delete_camera(
    camera_id: str,
    delete_events: bool = Query(False, description="Delete all events for this camera as well"),
    db: Session = Depends(get_db)
):
    """Delete a camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    related_data = crud.get_camera_related_data(db, camera_id)
    if related_data["has_related_data"] and not delete_events:
        raise HTTPException(
            status_code=400,
            detail=f"Camera has related data: {related_data['rules_count']} rules, {related_data['events_count']} events. Use delete_events=true to delete related events as well."
        )

    success = crud.delete_camera(db=db, camera_id=camera_id, delete_events=delete_events)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")

    camera_data = {
        "camera_id": camera.camera_id,
        "name": camera.name,
        "action": "delete"
    }
    await broadcast_camera_status_update(camera_data)

@app.get("/api/cameras/{camera_id}/detection-zones")
def get_detection_zones(camera_id: str, db: Session = Depends(get_db)):
    """Return detection zones for a specific camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    return {
        "camera_id": camera.camera_id,
        "detection_zones": camera.detection_zones or []
    }

@app.put("/api/cameras/{camera_id}/detection-zones")
async def update_detection_zones(
    camera_id: str,
    zones_data: dict,
    db: Session = Depends(get_db)
):
    """Update detection zones for a specific camera."""
    try:
        logger.info(f"Received detection zones update request for camera: {camera_id}")
        logger.info(f"Zones payload: {zones_data}")

        camera = crud.get_camera(db, camera_id=camera_id)
        if camera is None:
            logger.error(f"Camera not found: {camera_id}")
            raise HTTPException(status_code=404, detail="Camera not found")

        detection_zones = zones_data.get("detection_zones", [])
        logger.info(f"Updating detection zones: {detection_zones}")

        camera_update = schemas.CameraUpdate(detection_zones=detection_zones)
        updated_camera = crud.update_camera(db=db, camera_id=camera_id, camera_update=camera_update)

        if updated_camera is None:
            logger.error(f"Failed to update camera: {camera_id}")
            raise HTTPException(status_code=500, detail="Failed to update detection zones")

        logger.info(f"Detection zones updated for camera: {camera_id}")

        camera_data = {
            "camera_id": updated_camera.camera_id,
            "detection_zones": updated_camera.detection_zones,
            "action": "zones_updated"
        }
        await broadcast_camera_status_update(camera_data)

        return {
            "success": True,
            "camera_id": updated_camera.camera_id,
            "detection_zones": updated_camera.detection_zones or []
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error while updating detection zones: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")


@app.post("/api/notify", response_model=schemas.NotificationResponse)
async def notify_event(notification: schemas.NotificationRequest, db: Session = Depends(get_db)):
    """Endpoint for AI Processor notifications."""
    try:
        event_create = schemas.EventCreate(
            object_class=notification.object_class,
            camera_id=notification.camera_id,
            details=notification.details
        )

        event = crud.create_event(db=db, event=event_create)

        notification_settings = crud.get_notification_settings(db)

        if notification_settings:
            if notification_settings.email_enabled and notification_settings.email:
                await email_service.send_detection_notification(
                    to_email=notification_settings.email,
                    object_class=notification.object_class,
                    camera_id=notification.camera_id,
                    timestamp=event.timestamp.isoformat(),
                    details=notification.details
                )

            if notification_settings.discord_enabled and notification_settings.discord_webhook_url:
                await email_service.send_discord_notification(
                    webhook_url=notification_settings.discord_webhook_url,
                    object_class=notification.object_class,
                    camera_id=notification.camera_id,
                    timestamp=event.timestamp.isoformat(),
                    details=notification.details
                )

        logger.info(f"Registered event: {notification.object_class} on {notification.camera_id}")

        event_data = {
            "id": event.id,
            "object_class": event.object_class,
            "camera_id": event.camera_id,
            "timestamp": event.timestamp.isoformat(),
            "details": event.details
        }
        await broadcast_event_update(event_data)

        return schemas.NotificationResponse(
            success=True,
            message="Event recorded successfully",
            event_id=event.id
        )

    except Exception as e:
        logger.error(f"Failed to process notification: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to process notification"
        )

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    status_data = {"status": "healthy", "service": "eventdetect-backend"}

    await broadcast_status_update(status_data)

    return status_data

@app.get("/")
def root():
    """Main API info endpoint."""
    return {
        "message": "EventDetect API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }

@app.get("/api/camera/status")
def get_camera_status(db: Session = Depends(get_db)):
    """Check the status of the first active camera (backward compatibility)."""
    cameras = crud.get_active_cameras(db)
    if not cameras:
        return {
            "status": "error",
            "camera_id": "none",
            "camera_url": "none",
            "message": "No active cameras configured"
        }

    camera = cameras[0]
    return check_camera_status(camera.camera_id, camera.url, camera.name)

@app.get("/api/cameras/{camera_id}/status", response_model=schemas.CameraStatus)
def get_camera_status_by_id(camera_id: str, db: Session = Depends(get_db)):
    """Check status of a specific camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    return check_camera_status(camera.camera_id, camera.url, camera.name)

def check_camera_status(camera_id: str, camera_url: str, camera_name: str) -> schemas.CameraStatus:
    """Check camera status."""
    try:
        cap = cv2.VideoCapture(camera_url)
        if cap.isOpened():
            ret, frame = cap.read()
            cap.release()
            if ret:
                return schemas.CameraStatus(
                    status="online",
                    camera_id=camera_id,
                    camera_url=camera_url,
                    message=f"Camera '{camera_name}' is online"
                )

        return schemas.CameraStatus(
            status="offline",
            camera_id=camera_id,
            camera_url=camera_url,
            message=f"Could not connect to camera '{camera_name}'"
        )
    except Exception as e:
        logger.error(f"Error while checking camera status {camera_id}: {e}")
        return schemas.CameraStatus(
            status="error",
            camera_id=camera_id,
            camera_url=camera_url,
            message=f"Error: {str(e)}"
        )

@app.get("/api/camera/snapshot")
def get_camera_snapshot(db: Session = Depends(get_db)):
    """Get one frame from the first active camera (backward compatibility)."""
    cameras = crud.get_active_cameras(db)
    if not cameras:
        raise HTTPException(status_code=503, detail="No active cameras configured")

    camera = cameras[0]
    return get_camera_snapshot_by_id(camera.camera_id, db)

@app.get("/api/cameras/{camera_id}/snapshot")
def get_camera_snapshot_by_id(camera_id: str, db: Session = Depends(get_db)):
    """Get one frame from a specific camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    try:
        cap = cv2.VideoCapture(camera.url)
        if not cap.isOpened():
            raise HTTPException(status_code=503, detail=f"Could not connect to camera '{camera.name}'")

        ret, frame = cap.read()
        cap.release()

        if not ret:
            raise HTTPException(status_code=503, detail=f"Could not read frame from camera '{camera.name}'")

        _, buffer = cv2.imencode('.jpg', frame)
        frame_base64 = base64.b64encode(buffer).decode('utf-8')

        return {
            "success": True,
            "image": f"data:image/jpeg;base64,{frame_base64}",
            "timestamp": "now",
            "camera_id": camera_id,
            "camera_name": camera.name
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch camera snapshot {camera_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")

def generate_video_stream(camera_url: str, camera_id: str = "unknown"):
    """Generator do streamingu wideo."""
    cap = cv2.VideoCapture(camera_url)

    if not cap.isOpened():
        logger.error(f"Cannot open camera {camera_id}: {camera_url}")
        return

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                logger.warning(f"Could not read frame from camera {camera_id}")
                break

            height, width = frame.shape[:2]
            if width > 640:
                scale = 640 / width
                new_width = int(width * scale)
                new_height = int(height * scale)
                frame = cv2.resize(frame, (new_width, new_height))

            encode_params = [cv2.IMWRITE_JPEG_QUALITY, 60]
            _, buffer = cv2.imencode('.jpg', frame, encode_params)
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n'
                   b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n\r\n' +
                   frame_bytes + b'\r\n')
    except Exception as e:
        logger.error(f"Camera streaming error {camera_id}: {e}")
    finally:
        cap.release()

@app.get("/api/camera/stream")
def get_video_stream(db: Session = Depends(get_db)):
    """Video stream endpoint for first active camera (backward compatibility)."""
    cameras = crud.get_active_cameras(db)
    if not cameras:
        raise HTTPException(status_code=503, detail="No active cameras configured")

    camera = cameras[0]
    return get_video_stream_by_id(camera.camera_id, db)

@app.get("/api/cameras/{camera_id}/stream")
def get_video_stream_by_id(camera_id: str, db: Session = Depends(get_db)):
    """Video stream endpoint for a specific camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    try:
        return StreamingResponse(
            generate_video_stream(camera.url, camera_id),
            media_type="multipart/x-mixed-replace; boundary=frame",
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0",
                "Connection": "close"
            }
        )
    except Exception as e:
        logger.error(f"Failed to create camera stream {camera_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Stream error: {str(e)}")

@app.get("/api/camera/frame")
def get_camera_frame(db: Session = Depends(get_db)):
    """Get one JPEG frame from first active camera (backward compatibility)."""
    cameras = crud.get_active_cameras(db)
    if not cameras:
        raise HTTPException(status_code=503, detail="No active cameras configured")

    camera = cameras[0]
    return get_camera_frame_by_id(camera.camera_id, db)

@app.get("/api/cameras/{camera_id}/frame")
def get_camera_frame_by_id(camera_id: str, db: Session = Depends(get_db)):
    """Get one JPEG frame from a specific camera."""
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")

    try:
        cap = cv2.VideoCapture(camera.url)
        if not cap.isOpened():
            raise HTTPException(status_code=503, detail=f"Could not connect to camera '{camera.name}'")

        ret, frame = cap.read()
        cap.release()

        if not ret:
            raise HTTPException(status_code=503, detail=f"Could not read frame from camera '{camera.name}'")

        height, width = frame.shape[:2]
        if width > 640:
            scale = 640 / width
            new_width = int(width * scale)
            new_height = int(height * scale)
            frame = cv2.resize(frame, (new_width, new_height))

        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 80]
        _, buffer = cv2.imencode('.jpg', frame, encode_params)

        return StreamingResponse(
            io.BytesIO(buffer.tobytes()),
            media_type="image/jpeg",
            headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Pragma": "no-cache",
                "Expires": "0"
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch camera frame {camera_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}")


@app.get("/api/models", response_model=List[schemas.AIModelInfo])
async def get_available_models():
    """Get list of available YOLO models."""
    import os
    from pathlib import Path

    available_models = [
        {
            "filename": "yolov8n.pt",
            "name": "YOLOv8 Nano",
            "size": "nano",
            "description": "Fastest model for real-time workloads. Smallest size and memory footprint."
        },
        {
            "filename": "yolov8s.pt",
            "name": "YOLOv8 Small",
            "size": "small",
            "description": "Fast model with good accuracy. Balanced speed and quality."
        },
        {
            "filename": "yolov8m.pt",
            "name": "YOLOv8 Medium",
            "size": "medium",
            "description": "Medium-sized model with higher accuracy. Requires more compute."
        },
        {
            "filename": "yolov8l.pt",
            "name": "YOLOv8 Large",
            "size": "large",
            "description": "Large high-accuracy model. Slowest and most resource-intensive."
        },
        {
            "filename": "yolov8x.pt",
            "name": "YOLOv8 XLarge",
            "size": "xlarge",
            "description": "Largest model with best accuracy. Slowest and most resource-intensive."
        }
    ]

    models_dir = Path(__file__).parent
    existing_models = []

    for model in available_models:
        model_path = models_dir / model["filename"]
        exists = model_path.exists()
        existing_models.append({
            **model,
            "exists": exists
        })

    return existing_models

app = socketio.ASGIApp(sio, app)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

