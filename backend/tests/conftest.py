"""
Pytest configuration and fixtures for backend tests.
"""

import os
import pytest
from datetime import time
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from database import Base
from models import Camera, Rule, Event, NotificationSettings, User
import schemas


@pytest.fixture(scope="function")
def db_engine():
    """Creates engine database SQLite in-memory for tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def db_session(db_engine):
    """Creates session database for tests."""
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def sample_camera_data():
    """Sample data camera."""
    return {
        "camera_id": "test-camera-1",
        "name": "Test camera",
        "url": "rtsp://192.168.1.100:554/stream",
        "model": "yolov8n.pt",
        "is_active": True
    }


@pytest.fixture
def sample_camera(db_session, sample_camera_data):
    """Creates sample camera w database."""
    camera = Camera(**sample_camera_data)
    db_session.add(camera)
    db_session.commit()
    db_session.refresh(camera)
    return camera


@pytest.fixture
def sample_rule_data(sample_camera):
    """Sample data rule."""
    return {
        "name": "Test rule",
        "object_category": "people",
        "camera_id": sample_camera.camera_id,
        "time_start": time(8, 0),
        "time_end": time(18, 0),
        "min_confidence": 0.7,
        "min_objects": 1,
        "is_active": True
    }


@pytest.fixture
def sample_rule(db_session, sample_camera, sample_rule_data):
    """Creates sample rule w database."""
    rule = Rule(**sample_rule_data)
    db_session.add(rule)
    db_session.commit()
    db_session.refresh(rule)
    return rule


@pytest.fixture
def sample_event_data(sample_camera):
    """Sample data event."""
    return {
        "object_class": "person",
        "camera_id": sample_camera.camera_id,
        "details": {"confidence": 0.95, "bbox": [100, 200, 300, 400]}
    }


@pytest.fixture
def sample_event(db_session, sample_camera, sample_event_data):
    """Creates sample event w database."""
    event = Event(**sample_event_data)
    db_session.add(event)
    db_session.commit()
    db_session.refresh(event)
    return event


@pytest.fixture
def sample_notification_settings_data():
    """Sample data notification settings."""
    return {
        "email": "test@example.com",
        "is_enabled": True,
        "email_enabled": True,
        "discord_enabled": False,
        "discord_webhook_url": None
    }


@pytest.fixture
def sample_notification_settings(db_session, sample_notification_settings_data):
    """Creates sample notification settings w database."""
    settings = NotificationSettings(**sample_notification_settings_data)
    db_session.add(settings)
    db_session.commit()
    db_session.refresh(settings)
    return settings


@pytest.fixture
def sample_user_data():
    """Sample data user."""
    return {
        "username": "testuser",
        "hashed_password": "$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.Smv0xc4nRKXMWG"
    }


@pytest.fixture
def sample_user(db_session, sample_user_data):
    """Creates samplego user w database."""
    user = User(**sample_user_data)
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def multiple_cameras(db_session):
    """Creates wiele cameras for tests."""
    cameras_data = [
        {"camera_id": "cam-1", "name": "Camera 1", "url": "rtsp://1", "is_active": True},
        {"camera_id": "cam-2", "name": "Camera 2", "url": "rtsp://2", "is_active": True},
        {"camera_id": "cam-3", "name": "Camera 3", "url": "rtsp://3", "is_active": False},
    ]
    cameras = []
    for data in cameras_data:
        camera = Camera(**data)
        db_session.add(camera)
        cameras.append(camera)
    db_session.commit()
    for camera in cameras:
        db_session.refresh(camera)
    return cameras


@pytest.fixture
def multiple_events(db_session, sample_camera):
    """Creates events for tests."""
    events = []
    for i in range(5):
        event = Event(
            object_class=f"object_{i}",
            camera_id=sample_camera.camera_id,
            details={"index": i}
        )
        db_session.add(event)
        events.append(event)
    db_session.commit()
    for event in events:
        db_session.refresh(event)
    return events
