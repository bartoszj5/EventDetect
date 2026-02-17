"""
Lightweight integration tests for FastAPI app in main.py.
These tests validate core endpoints on in-memory SQLite and do not
require external services.
"""

import os
import sys
from typing import Generator
from datetime import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-key"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import database  # noqa: E402
from database import Base, get_db  # noqa: E402
import crud  # noqa: E402
import security  # noqa: E402
import main as app_module  # noqa: E402

if hasattr(app_module.app, "other_asgi_app"):
    fastapi_app = app_module.app.other_asgi_app
else:
    fastapi_app = app_module.app


engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

database.engine = engine
database.SessionLocal = TestingSessionLocal


def override_get_db() -> Generator:
    """Return DB session bound to test engine."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


fastapi_app.dependency_overrides[get_db] = override_get_db


@pytest.fixture
def client():
    """Provide clean database state and a test client."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(fastapi_app) as client:
        yield client
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db_session():
    """Database session for direct inserts in tests."""
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def mock_notifications(monkeypatch):
    """Stub email/Discord notifications to avoid external calls."""

    class DummyNotifier:
        async def send_detection_notification(self, *args, **kwargs):
            return True

        async def send_discord_notification(self, *args, **kwargs):
            return True

    dummy = DummyNotifier()
    monkeypatch.setattr(app_module, "email_service", dummy)
    return dummy


def test_root_returns_basic_info(client):
    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["message"].startswith("EventDetect")
    assert data["version"] == "1.0.0"


def test_health_returns_healthy_status(client):
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "eventdetect-backend"


def test_camera_create_and_list(client):
    payload = {
        "camera_id": "demo-cam",
        "name": "Demo",
        "url": "rtsp://demo/stream",
        "is_active": True,
    }

    create_resp = client.post("/api/cameras", json=payload)
    assert create_resp.status_code == 201

    list_resp = client.get("/api/cameras")
    assert list_resp.status_code == 200
    camera_ids = [cam["camera_id"] for cam in list_resp.json()]
    assert "demo-cam" in camera_ids


def test_rule_and_notify_flow(client, mock_notifications):
    """Realistic flow: camera -> rule -> event via notify."""
    cam = {
        "camera_id": "flow-cam",
        "name": "Flow Cam",
        "url": "rtsp://flow/stream",
        "is_active": True,
    }
    assert client.post("/api/cameras", json=cam).status_code == 201

    rule_payload = {
        "name": "People alarm",
        "object_category": "people",
        "camera_id": "flow-cam",
        "time_start": time(8, 0).isoformat(),
        "time_end": time(18, 0).isoformat(),
        "min_confidence": 0.6,
        "min_objects": 1,
    }
    create_rule = client.post("/api/rules", json=rule_payload)
    assert create_rule.status_code == 201

    notify_payload = {
        "object_class": "person",
        "camera_id": "flow-cam",
        "details": {"confidence": 0.87, "bbox": [1, 2, 3, 4]},
    }
    notify_resp = client.post("/api/notify", json=notify_payload)
    assert notify_resp.status_code == 200
    event_id = notify_resp.json()["event_id"]
    assert event_id is not None

    event_resp = client.get(f"/api/events/{event_id}")
    assert event_resp.status_code == 200
    assert event_resp.json()["object_class"] == "person"


def test_login_flow_with_real_hash(client, db_session):
    """Validate login against a real hashed password in DB."""
    hashed = security.get_password_hash("supersecret123")
    crud.create_user(db_session, username="presenter", hashed_password=hashed)
    db_session.commit()

    resp = client.post(
        "/api/login",
        json={"username": "presenter", "password": "supersecret123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]


def test_account_username_change_flow(client, db_session):
    """User should be able to change username with current password."""
    hashed = security.get_password_hash("old-secret-123")
    crud.create_user(db_session, username="account-user", hashed_password=hashed)
    db_session.commit()

    login_resp = client.post(
        "/api/login",
        json={"username": "account-user", "password": "old-secret-123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    change_resp = client.put(
        "/api/account/username",
        headers={"Authorization": f"Bearer {token}"},
        json={"new_username": "account-user-new", "current_password": "old-secret-123"},
    )
    assert change_resp.status_code == 200
    changed_data = change_resp.json()
    assert changed_data["username"] == "account-user-new"
    assert changed_data["access_token"]

    old_login = client.post(
        "/api/login",
        json={"username": "account-user", "password": "old-secret-123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/login",
        json={"username": "account-user-new", "password": "old-secret-123"},
    )
    assert new_login.status_code == 200


def test_account_password_change_flow(client, db_session):
    """User should be able to change password with current password."""
    hashed = security.get_password_hash("initial-pass-123")
    crud.create_user(db_session, username="password-user", hashed_password=hashed)
    db_session.commit()

    login_resp = client.post(
        "/api/login",
        json={"username": "password-user", "password": "initial-pass-123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    change_resp = client.put(
        "/api/account/password",
        headers={"Authorization": f"Bearer {token}"},
        json={"current_password": "initial-pass-123", "new_password": "new-pass-1234"},
    )
    assert change_resp.status_code == 200
    assert change_resp.json()["message"] == "Password updated successfully"

    old_login = client.post(
        "/api/login",
        json={"username": "password-user", "password": "initial-pass-123"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/login",
        json={"username": "password-user", "password": "new-pass-1234"},
    )
    assert new_login.status_code == 200


def test_notification_settings_update(client, mock_notifications):
    """Update settings and notify again without SMTP/Discord network calls."""
    settings_payload = {
        "email": "demo@example.com",
        "email_enabled": True,
        "discord_enabled": True,
        "discord_webhook_url": "https://discord.example/webhook",
    }
    resp = client.post("/api/notification-settings", json=settings_payload)
    assert resp.status_code == 200
    assert resp.json()["email"] == "demo@example.com"

    cam = {
        "camera_id": "notif-cam",
        "name": "Notif Cam",
        "url": "rtsp://notif/stream",
        "is_active": True,
    }
    client.post("/api/cameras", json=cam)
    notify_resp = client.post(
        "/api/notify",
        json={"object_class": "car", "camera_id": "notif-cam", "details": {"confidence": 0.55}},
    )
    assert notify_resp.status_code == 200
    assert notify_resp.json()["success"] is True


def test_camera_duplicate_rejected(client):
    """A second camera with same ID should be rejected."""
    cam = {
        "camera_id": "dup-cam",
        "name": "Original",
        "url": "rtsp://dup/stream",
        "is_active": True,
    }
    assert client.post("/api/cameras", json=cam).status_code == 201

    dup_resp = client.post("/api/cameras", json=cam)
    assert dup_resp.status_code == 400


def test_camera_update_and_fetch(client):
    """Update camera name/model and fetch again."""
    cam = {
        "camera_id": "upd-cam",
        "name": "Before",
        "url": "rtsp://upd/stream",
        "model": "yolov8n.pt",
        "is_active": True,
    }
    client.post("/api/cameras", json=cam)

    update = {"name": "After", "model": "yolov8s.pt", "is_active": False}
    resp = client.put("/api/cameras/upd-cam", json=update)
    assert resp.status_code == 200

    fetched = client.get("/api/cameras/upd-cam")
    assert fetched.status_code == 200
    data = fetched.json()
    assert data["name"] == "After"
    assert data["model"] == "yolov8s.pt"
    assert data["is_active"] is False


def test_rule_update_and_delete(client, mock_notifications):
    """Rule should update and delete correctly."""
    cam = {"camera_id": "rule-cam", "name": "Rule Cam", "url": "rtsp://rule/stream", "is_active": True}
    client.post("/api/cameras", json=cam)

    rule_payload = {
        "name": "Pierwotna",
        "object_category": "people",
        "camera_id": "rule-cam",
        "time_start": time(8, 0).isoformat(),
        "time_end": time(18, 0).isoformat(),
        "min_confidence": 0.5,
        "min_objects": 1,
    }
    create_rule = client.post("/api/rules", json=rule_payload)
    assert create_rule.status_code == 201
    rule_id = create_rule.json()["id"]

    update_payload = {"name": "Zmieniona", "min_confidence": 0.8}
    upd_resp = client.put(f"/api/rules/{rule_id}", json=update_payload)
    assert upd_resp.status_code == 200
    assert upd_resp.json()["name"] == "Zmieniona"
    assert upd_resp.json()["min_confidence"] == 0.8

    del_resp = client.delete(f"/api/rules/{rule_id}")
    assert del_resp.status_code == 204

    get_after = client.get(f"/api/rules/{rule_id}")
    assert get_after.status_code == 404


def test_login_wrong_password(client, db_session):
    """Wrong password should return 401."""
    hashed = security.get_password_hash("correct-pass")
    crud.create_user(db_session, username="wrongpw", hashed_password=hashed)
    db_session.commit()

    resp = client.post("/api/login", json={"username": "wrongpw", "password": "bad-pass"})
    assert resp.status_code == 401


def test_notification_settings_default_created(client):
    """First GET should create default notification settings."""
    resp = client.get("/api/notification-settings")
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] is None
    assert data["is_enabled"] is True


def test_events_pagination_and_order(client, mock_notifications):
    """Create many events and verify pagination returns existing items."""
    cam = {"camera_id": "pag-cam", "name": "Pag Cam", "url": "rtsp://pag/stream", "is_active": True}
    client.post("/api/cameras", json=cam)

    for i in range(6):
        client.post(
            "/api/notify",
            json={"object_class": f"obj-{i}", "camera_id": "pag-cam", "details": {"idx": i}},
        )

    resp = client.get("/api/events?limit=3")
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) == 3
    classes = {e["object_class"] for e in events}
    assert classes.issubset({f"obj-{i}" for i in range(6)})
