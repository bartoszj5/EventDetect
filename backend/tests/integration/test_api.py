"""
Integration tests for FastAPI API.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from typing import List

from database import Base
from models import Camera, Rule, Event, NotificationSettings, User
import crud
import schemas
import security


TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_test_db():
    """Dependency for retrieving a database session for tests."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


test_app = FastAPI()


@test_app.get("/")
def root():
    return {"message": "EventDetect API", "version": "1.0.0"}


@test_app.get("/health")
def health_check():
    return {"status": "healthy", "service": "eventdetect-backend"}


@test_app.get("/api/cameras", response_model=List[schemas.Camera])
def get_cameras(skip: int = 0, limit: int = 100, db: Session = Depends(get_test_db)):
    return crud.get_cameras(db, skip=skip, limit=limit)


@test_app.get("/api/cameras/active", response_model=List[schemas.Camera])
def get_active_cameras(db: Session = Depends(get_test_db)):
    return crud.get_active_cameras(db)


@test_app.get("/api/cameras/{camera_id}", response_model=schemas.Camera)
def get_camera(camera_id: str, db: Session = Depends(get_test_db)):
    camera = crud.get_camera(db, camera_id=camera_id)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera


@test_app.post("/api/cameras", response_model=schemas.Camera, status_code=status.HTTP_201_CREATED)
def create_camera(camera: schemas.CameraCreate, db: Session = Depends(get_test_db)):
    existing = crud.get_camera(db, camera.camera_id)
    if existing:
        raise HTTPException(status_code=400, detail=f"Camera with ID '{camera.camera_id}' already exists")
    return crud.create_camera(db=db, camera=camera)


@test_app.put("/api/cameras/{camera_id}", response_model=schemas.Camera)
def update_camera(camera_id: str, camera_update: schemas.CameraUpdate, db: Session = Depends(get_test_db)):
    camera = crud.update_camera(db=db, camera_id=camera_id, camera_update=camera_update)
    if camera is None:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera


@test_app.delete("/api/cameras/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_camera(camera_id: str, db: Session = Depends(get_test_db)):
    success = crud.delete_camera(db=db, camera_id=camera_id)
    if not success:
        raise HTTPException(status_code=404, detail="Camera not found")


@test_app.get("/api/rules", response_model=List[schemas.Rule])
def get_rules(skip: int = 0, limit: int = 100, db: Session = Depends(get_test_db)):
    return crud.get_rules(db, skip=skip, limit=limit)


@test_app.get("/api/rules/{rule_id}", response_model=schemas.Rule)
def get_rule(rule_id: int, db: Session = Depends(get_test_db)):
    rule = crud.get_rule(db, rule_id=rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@test_app.post("/api/rules", response_model=schemas.Rule, status_code=status.HTTP_201_CREATED)
def create_rule(rule: schemas.RuleCreate, db: Session = Depends(get_test_db)):
    return crud.create_rule(db=db, rule=rule)


@test_app.put("/api/rules/{rule_id}", response_model=schemas.Rule)
def update_rule(
    rule_id: int,
    rule_update: schemas.RuleUpdate | None = None,
    db: Session = Depends(get_test_db),
):
    if rule_update is None:
        rule_update = schemas.RuleUpdate()

    rule = crud.update_rule(db=db, rule_id=rule_id, rule_update=rule_update)
    if rule is None:
        raise HTTPException(status_code=404, detail="Rule not found")
    return rule


@test_app.delete("/api/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, db: Session = Depends(get_test_db)):
    success = crud.delete_rule(db=db, rule_id=rule_id)
    if not success:
        raise HTTPException(status_code=404, detail="Rule not found")


@test_app.get("/api/events", response_model=List[schemas.Event])
def get_events(skip: int = 0, limit: int = 20, db: Session = Depends(get_test_db)):
    return crud.get_events(db, skip=skip, limit=limit)

@test_app.get("/api/events/count", response_model=schemas.EventCountResponse)
def get_events_count(db: Session = Depends(get_test_db)):
    return {"total": crud.get_events_count(db)}


@test_app.get("/api/events/{event_id}", response_model=schemas.Event)
def get_event(event_id: int, db: Session = Depends(get_test_db)):
    event = crud.get_event(db, event_id=event_id)
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@test_app.get("/api/notification-settings", response_model=schemas.NotificationSettings)
def get_notification_settings(db: Session = Depends(get_test_db)):
    settings = crud.get_notification_settings(db)
    if settings is None:
        default = schemas.NotificationSettingsCreate(email=None, is_enabled=True)
        settings = crud.create_or_update_notification_settings(db=db, settings=default)
    return settings


@test_app.post("/api/notification-settings", response_model=schemas.NotificationSettings)
def update_notification_settings(settings: schemas.NotificationSettingsUpdate, db: Session = Depends(get_test_db)):
    return crud.create_or_update_notification_settings(db=db, settings=settings)


@test_app.post("/api/notify", response_model=schemas.NotificationResponse)
def notify_event(notification: schemas.NotificationRequest, db: Session = Depends(get_test_db)):
    event_create = schemas.EventCreate(
        object_class=notification.object_class,
        camera_id=notification.camera_id,
        details=notification.details
    )
    event = crud.create_event(db=db, event=event_create)
    return schemas.NotificationResponse(
        success=True,
        message="Event has been recorded",
        event_id=event.id
    )


@test_app.post("/api/login", response_model=schemas.Token)
def login(user_credentials: schemas.UserLogin, db: Session = Depends(get_test_db)):
    user = crud.get_user_by_username(db, user_credentials.username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    if not security.verify_password(user_credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account is inactive"
        )
    access_token = security.create_access_token(data={"sub": user.username})
    return schemas.Token(access_token=access_token, token_type="bearer")


@pytest.fixture(scope="function")
def client():
    """Creates a test client with a clean database."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield TestClient(test_app)
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def test_camera(client):
    """Creates a test camera via API."""
    camera_data = {
        "camera_id": "test-cam-api",
        "name": "Test Camera API",
        "url": "rtsp://test/stream",
        "is_active": True
    }
    response = client.post("/api/cameras", json=camera_data)
    return type('Camera', (), response.json())()


@pytest.fixture
def test_user(client):
    """Creates a test user directly in the database."""
    session = TestingSessionLocal()
    try:
        hashed_password = security.get_password_hash("testpassword123")
        user = User(
            username="testuser",
            hashed_password=hashed_password,
            is_active=True
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user
    finally:
        session.close()


class TestRootEndpoints:
    """Tests basic endpoints."""

    def test_root(self, client):
        """Test main endpoint."""
        response = client.get("/")

        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "version" in data

    def test_health(self, client):
        """Test health-check endpoint."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestCameraAPI:
    """Tests API cameras."""

    def test_get_cameras_empty(self, client):
        """Test retrieving an empty camera list."""
        response = client.get("/api/cameras")

        assert response.status_code == 200
        assert response.json() == []

    def test_create_camera(self, client):
        """Test creating camera."""
        camera_data = {
            "camera_id": "new-cam",
            "name": "New camera",
            "url": "rtsp://new/stream",
            "model": "yolov8n.pt",
            "is_active": True
        }
        response = client.post("/api/cameras", json=camera_data)

        assert response.status_code == 201
        data = response.json()
        assert data["camera_id"] == "new-cam"
        assert data["name"] == "New camera"

    def test_create_camera_duplicate(self, client, test_camera):
        """Test creating a duplicate camera."""
        camera_data = {
            "camera_id": test_camera.camera_id,
            "name": "Duplicate",
            "url": "rtsp://dup/stream"
        }
        response = client.post("/api/cameras", json=camera_data)

        assert response.status_code == 400

    def test_get_camera(self, client, test_camera):
        """Test retrieving single camera."""
        response = client.get(f"/api/cameras/{test_camera.camera_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["camera_id"] == test_camera.camera_id
        assert data["name"] == test_camera.name

    def test_get_camera_not_found(self, client):
        """Test retrieving non-existent camera."""
        response = client.get("/api/cameras/nonexistent")

        assert response.status_code == 404

    def test_update_camera(self, client, test_camera):
        """Test updating camera."""
        update_data = {"name": "Updated name"}
        response = client.put(f"/api/cameras/{test_camera.camera_id}", json=update_data)

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated name"

    def test_update_camera_not_found(self, client):
        """Test updating non-existent camera."""
        update_data = {"name": "Test"}
        response = client.put("/api/cameras/nonexistent", json=update_data)

        assert response.status_code == 404

    def test_delete_camera(self, client):
        """Test deleting camera."""
        camera_data = {
            "camera_id": "to-delete-cam",
            "name": "Camera to delete",
            "url": "rtsp://delete/stream",
            "is_active": True
        }
        create_response = client.post("/api/cameras", json=camera_data)
        assert create_response.status_code == 201
        camera_id = create_response.json()["camera_id"]

        check_response = client.get(f"/api/cameras/{camera_id}")
        assert check_response.status_code == 200

        response = client.delete(f"/api/cameras/{camera_id}")
        assert response.status_code == 204

        get_response = client.get(f"/api/cameras/{camera_id}")
        assert get_response.status_code == 404

    def test_delete_camera_not_found(self, client):
        """Test deleting non-existent camera."""
        response = client.delete("/api/cameras/nonexistent")

        assert response.status_code == 404

    def test_get_active_cameras(self, client):
        """Test retrieving active cameras."""
        active_data = {"camera_id": "active", "name": "Active", "url": "rtsp://a", "is_active": True}
        inactive_data = {"camera_id": "inactive", "name": "Inactive", "url": "rtsp://i", "is_active": False}
        client.post("/api/cameras", json=active_data)
        client.post("/api/cameras", json=inactive_data)

        response = client.get("/api/cameras/active")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 1
        assert data[0]["camera_id"] == "active"


class TestRuleAPI:
    """Tests API rules."""

    def test_get_rules_empty(self, client):
        """Test retrieving an empty rule list."""
        response = client.get("/api/rules")

        assert response.status_code == 200
        assert response.json() == []

    def test_create_rule(self, client, test_camera):
        """Test creating rule."""
        rule_data = {
            "name": "New rule",
            "object_category": "people",
            "camera_id": test_camera.camera_id,
            "time_start": "08:00:00",
            "time_end": "18:00:00",
            "min_confidence": 0.7,
            "min_objects": 1,
            "is_active": True
        }
        response = client.post("/api/rules", json=rule_data)

        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "New rule"
        assert data["object_category"] == "people"

    def test_get_rule(self, client, test_camera):
        """Test retrieving single rule."""
        rule_data = {
            "name": "Test rule",
            "object_category": "vehicles",
            "camera_id": test_camera.camera_id,
            "time_start": "08:00:00",
            "time_end": "18:00:00"
        }
        create_response = client.post("/api/rules", json=rule_data)
        rule_id = create_response.json()["id"]

        response = client.get(f"/api/rules/{rule_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Test rule"

    def test_get_rule_not_found(self, client):
        """Test retrieving non-existent rule."""
        response = client.get("/api/rules/99999")

        assert response.status_code == 404

    def test_update_rule(self, client, test_camera):
        """Test updating rule."""
        rule_data = {
            "name": "Original",
            "object_category": "people",
            "camera_id": test_camera.camera_id,
            "time_start": "08:00:00",
            "time_end": "18:00:00"
        }
        create_response = client.post("/api/rules", json=rule_data)
        rule_id = create_response.json()["id"]

        update_data = {"name": "Updated", "min_confidence": 0.9}
        response = client.put(f"/api/rules/{rule_id}", json=update_data)

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated"
        assert data["min_confidence"] == 0.9

    def test_update_rule_without_payload(self, client, test_camera):
        """Test updating rule with empty payload body."""
        rule_data = {
            "name": "Original",
            "object_category": "people",
            "camera_id": test_camera.camera_id,
            "time_start": "08:00:00",
            "time_end": "18:00:00"
        }
        create_response = client.post("/api/rules", json=rule_data)
        rule_id = create_response.json()["id"]

        response = client.put(f"/api/rules/{rule_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == rule_id
        assert data["name"] == "Original"

    def test_delete_rule(self, client, test_camera):
        """Test deleting rule."""
        rule_data = {
            "name": "To delete",
            "object_category": "people",
            "camera_id": test_camera.camera_id,
            "time_start": "08:00:00",
            "time_end": "18:00:00"
        }
        create_response = client.post("/api/rules", json=rule_data)
        rule_id = create_response.json()["id"]

        response = client.delete(f"/api/rules/{rule_id}")

        assert response.status_code == 204


class TestEventAPI:
    """Tests API events."""

    def test_get_events_empty(self, client):
        """Test retrieving an empty event list."""
        response = client.get("/api/events")

        assert response.status_code == 200
        assert response.json() == []

    def test_get_event(self, client, test_camera):
        """Test retrieving a single event."""
        notification_data = {
            "object_class": "person",
            "camera_id": test_camera.camera_id,
            "details": {"confidence": 0.95}
        }
        notify_response = client.post("/api/notify", json=notification_data)
        event_id = notify_response.json()["event_id"]

        response = client.get(f"/api/events/{event_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["object_class"] == "person"

    def test_get_event_not_found(self, client):
        """Test retrieving non-existent event."""
        response = client.get("/api/events/99999")

        assert response.status_code == 404

    def test_get_events_count(self, client, test_camera):
        """Test retrieving total count events."""
        for i in range(3):
            notification_data = {
                "object_class": f"object-{i}",
                "camera_id": test_camera.camera_id
            }
            client.post("/api/notify", json=notification_data)

        response = client.get("/api/events/count")

        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3


class TestNotifyAPI:
    """Tests API notifications."""

    def test_notify_event(self, client, test_camera):
        """Test creating an event notification."""
        notification_data = {
            "object_class": "person",
            "camera_id": test_camera.camera_id,
            "details": {"confidence": 0.95}
        }
        response = client.post("/api/notify", json=notification_data)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["event_id"] is not None


class TestNotificationSettingsAPI:
    """Tests API notification settings."""

    def test_get_notification_settings_default(self, client):
        """Test retrieving default notification settings."""
        response = client.get("/api/notification-settings")

        assert response.status_code == 200
        data = response.json()
        assert "email" in data

    def test_update_notification_settings(self, client):
        """Test updating notification settings."""
        settings_data = {
            "email": "test@example.com",
            "email_enabled": True,
            "discord_enabled": True,
            "discord_webhook_url": "https://discord.com/webhook/123"
        }
        response = client.post("/api/notification-settings", json=settings_data)

        assert response.status_code == 200
        data = response.json()
        assert data["email"] == "test@example.com"
        assert data["email_enabled"] is True


class TestLoginAPI:
    """Tests API login."""

    def test_login_success(self, client, test_user):
        """Test successful login."""
        login_data = {
            "username": "testuser",
            "password": "testpassword123"
        }
        response = client.post("/api/login", json=login_data)

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client, test_user):
        """Test login with invalid password."""
        login_data = {
            "username": "testuser",
            "password": "wrongpassword"
        }
        response = client.post("/api/login", json=login_data)

        assert response.status_code == 401

    def test_login_user_not_found(self, client):
        """Test login non-existent user."""
        login_data = {
            "username": "nonexistent",
            "password": "password"
        }
        response = client.post("/api/login", json=login_data)

        assert response.status_code == 401

    def test_login_inactive_user(self, client):
        """Test login inactive user."""
        session = TestingSessionLocal()
        try:
            hashed_password = security.get_password_hash("password")
            user = User(
                username="inactive",
                hashed_password=hashed_password,
                is_active=False
            )
            session.add(user)
            session.commit()
        finally:
            session.close()

        login_data = {
            "username": "inactive",
            "password": "password"
        }
        response = client.post("/api/login", json=login_data)

        assert response.status_code == 400


class TestPagination:
    """Pagination tests."""

    def test_cameras_pagination(self, client):
        """Test camera pagination."""
        for i in range(5):
            camera_data = {
                "camera_id": f"cam-{i}",
                "name": f"Camera {i}",
                "url": f"rtsp://{i}",
                "is_active": True
            }
            client.post("/api/cameras", json=camera_data)

        response = client.get("/api/cameras?limit=2")
        assert len(response.json()) == 2

        response = client.get("/api/cameras?skip=3&limit=10")
        assert len(response.json()) == 2

    def test_events_pagination(self, client, test_camera):
        """Test event pagination."""
        for i in range(10):
            notification_data = {
                "object_class": f"object-{i}",
                "camera_id": test_camera.camera_id
            }
            client.post("/api/notify", json=notification_data)

        response = client.get("/api/events?limit=5")
        assert len(response.json()) == 5
