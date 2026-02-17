"""
Unit tests for operacji CRUD.
"""

import pytest
from datetime import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from models import Camera, Rule, Event, NotificationSettings, User
import crud
import schemas


class TestCameraCRUD:
    """Tests CRUD for cameras."""

    def test_create_camera(self, db_session, sample_camera_data):
        """Test creating camera."""
        camera_create = schemas.CameraCreate(**sample_camera_data)
        camera = crud.create_camera(db_session, camera_create)

        assert camera.camera_id == sample_camera_data["camera_id"]
        assert camera.name == sample_camera_data["name"]
        assert camera.url == sample_camera_data["url"]
        assert camera.model == sample_camera_data["model"]
        assert camera.is_active == sample_camera_data["is_active"]

    def test_get_camera(self, db_session, sample_camera):
        """Test retrieving camera po ID."""
        camera = crud.get_camera(db_session, sample_camera.camera_id)

        assert camera is not None
        assert camera.camera_id == sample_camera.camera_id
        assert camera.name == sample_camera.name

    def test_get_camera_not_found(self, db_session):
        """Test retrieving non-existent camera."""
        camera = crud.get_camera(db_session, "non-existent-camera")

        assert camera is None

    def test_get_cameras(self, db_session, multiple_cameras):
        """Test retrieving camera list."""
        cameras = crud.get_cameras(db_session)

        assert len(cameras) == 3

    def test_get_cameras_with_pagination(self, db_session, multiple_cameras):
        """Test retrieving cameras with pagination."""
        cameras = crud.get_cameras(db_session, skip=1, limit=1)

        assert len(cameras) == 1

    def test_get_active_cameras(self, db_session, multiple_cameras):
        """Test retrieving tylko active cameras."""
        cameras = crud.get_active_cameras(db_session)

        assert len(cameras) == 2
        for camera in cameras:
            assert camera.is_active is True

    def test_update_camera(self, db_session, sample_camera):
        """Test updating camera."""
        camera_update = schemas.CameraUpdate(name="Updated name")
        updated_camera = crud.update_camera(db_session, sample_camera.camera_id, camera_update)

        assert updated_camera is not None
        assert updated_camera.name == "Updated name"
        assert updated_camera.url == sample_camera.url

    def test_update_camera_not_found(self, db_session):
        """Test updating non-existent camera."""
        camera_update = schemas.CameraUpdate(name="Test")
        updated_camera = crud.update_camera(db_session, "non-existent", camera_update)

        assert updated_camera is None

    def test_delete_camera(self, db_session, sample_camera):
        """Test deleting camera."""
        result = crud.delete_camera(db_session, sample_camera.camera_id)

        assert result is True
        assert crud.get_camera(db_session, sample_camera.camera_id) is None

    def test_delete_camera_not_found(self, db_session):
        """Test deleting non-existent camera."""
        result = crud.delete_camera(db_session, "non-existent")

        assert result is False

    def test_get_camera_related_data(self, db_session, sample_camera, sample_rule, sample_event):
        """Test retrieving related data camera."""
        related_data = crud.get_camera_related_data(db_session, sample_camera.camera_id)

        assert related_data["rules_count"] == 1
        assert related_data["events_count"] == 1
        assert related_data["has_related_data"] is True

    def test_get_camera_related_data_no_data(self, db_session, sample_camera):
        """Test retrieving related data camera bez danych."""
        related_data = crud.get_camera_related_data(db_session, sample_camera.camera_id)

        assert related_data["rules_count"] == 0
        assert related_data["events_count"] == 0
        assert related_data["has_related_data"] is False


class TestRuleCRUD:
    """Tests CRUD for rules."""

    def test_create_rule(self, db_session, sample_camera, sample_rule_data):
        """Test creating rule."""
        rule_create = schemas.RuleCreate(**sample_rule_data)
        rule = crud.create_rule(db_session, rule_create)

        assert rule.name == sample_rule_data["name"]
        assert rule.object_category == sample_rule_data["object_category"]
        assert rule.camera_id == sample_camera.camera_id
        assert rule.min_confidence == sample_rule_data["min_confidence"]
        assert rule.min_objects == sample_rule_data["min_objects"]

    def test_get_rule(self, db_session, sample_rule):
        """Test retrieving rule po ID."""
        rule = crud.get_rule(db_session, sample_rule.id)

        assert rule is not None
        assert rule.id == sample_rule.id
        assert rule.name == sample_rule.name

    def test_get_rule_not_found(self, db_session):
        """Test retrieving non-existent rule."""
        rule = crud.get_rule(db_session, 99999)

        assert rule is None

    def test_get_rules(self, db_session, sample_rule):
        """Test retrieving rule list."""
        rules = crud.get_rules(db_session)

        assert len(rules) >= 1

    def test_get_active_rules(self, db_session, sample_camera):
        """Test retrieving tylko active rules."""
        active_rule = Rule(
            name="Active", object_category="people", camera_id=sample_camera.camera_id,
            time_start=time(8, 0), time_end=time(18, 0), is_active=True
        )
        inactive_rule = Rule(
            name="Inactive", object_category="vehicles", camera_id=sample_camera.camera_id,
            time_start=time(8, 0), time_end=time(18, 0), is_active=False
        )
        db_session.add_all([active_rule, inactive_rule])
        db_session.commit()

        active_rules = crud.get_active_rules(db_session)

        assert len(active_rules) == 1
        assert active_rules[0].name == "Active"

    def test_update_rule(self, db_session, sample_rule):
        """Test updating rule."""
        rule_update = schemas.RuleUpdate(name="Updated rule", min_confidence=0.9)
        updated_rule = crud.update_rule(db_session, sample_rule.id, rule_update)

        assert updated_rule is not None
        assert updated_rule.name == "Updated rule"
        assert updated_rule.min_confidence == 0.9
        assert updated_rule.object_category == sample_rule.object_category

    def test_update_rule_not_found(self, db_session):
        """Test updating non-existent rule."""
        rule_update = schemas.RuleUpdate(name="Test")
        updated_rule = crud.update_rule(db_session, 99999, rule_update)

        assert updated_rule is None

    def test_delete_rule(self, db_session, sample_rule):
        """Test deleting rule."""
        rule_id = sample_rule.id
        result = crud.delete_rule(db_session, rule_id)

        assert result is True
        assert crud.get_rule(db_session, rule_id) is None

    def test_delete_rule_not_found(self, db_session):
        """Test deleting non-existent rule."""
        result = crud.delete_rule(db_session, 99999)

        assert result is False


class TestEventCRUD:
    """Tests CRUD for events."""

    def test_create_event(self, db_session, sample_camera, sample_event_data):
        """Test creating event."""
        event_create = schemas.EventCreate(**sample_event_data)
        event = crud.create_event(db_session, event_create)

        assert event.object_class == sample_event_data["object_class"]
        assert event.camera_id == sample_camera.camera_id
        assert event.details == sample_event_data["details"]
        assert event.timestamp is not None

    def test_get_event(self, db_session, sample_event):
        """Test retrieving event po ID."""
        event = crud.get_event(db_session, sample_event.id)

        assert event is not None
        assert event.id == sample_event.id
        assert event.object_class == sample_event.object_class

    def test_get_event_not_found(self, db_session):
        """Test retrieving non-existent event."""
        event = crud.get_event(db_session, 99999)

        assert event is None

    def test_get_events(self, db_session, multiple_events):
        """Test retrieving event list."""
        events = crud.get_events(db_session)

        assert len(events) == 5

    def test_get_events_with_limit(self, db_session, multiple_events):
        """Test retrieving events with limitem."""
        events = crud.get_events(db_session, limit=3)

        assert len(events) == 3

    def test_get_events_count(self, db_session, multiple_events):
        """Test retrieving total count events."""
        total = crud.get_events_count(db_session)

        assert total == 5

    def test_get_events_by_camera(self, db_session, sample_camera, multiple_events):
        """Test retrieving events for specific camera."""
        events = crud.get_events_by_camera(db_session, sample_camera.camera_id)

        assert len(events) == 5
        for event in events:
            assert event.camera_id == sample_camera.camera_id

    def test_get_events_by_object_class(self, db_session, sample_camera):
        """Test retrieving events for specific type object."""
        event1 = Event(object_class="person", camera_id=sample_camera.camera_id)
        event2 = Event(object_class="person", camera_id=sample_camera.camera_id)
        event3 = Event(object_class="car", camera_id=sample_camera.camera_id)
        db_session.add_all([event1, event2, event3])
        db_session.commit()

        events = crud.get_events_by_object_class(db_session, "person")

        assert len(events) == 2
        for event in events:
            assert event.object_class == "person"


class TestNotificationSettingsCRUD:
    """Tests CRUD for notification settings."""

    def test_get_notification_settings_empty(self, db_session):
        """Test retrieving settings when missing in the database."""
        settings = crud.get_notification_settings(db_session)

        assert settings is None

    def test_get_notification_settings(self, db_session, sample_notification_settings):
        """Test retrieving notification settings."""
        settings = crud.get_notification_settings(db_session)

        assert settings is not None
        assert settings.email == sample_notification_settings.email

    def test_create_notification_settings(self, db_session, sample_notification_settings_data):
        """Test creating notification settings."""
        settings_update = schemas.NotificationSettingsUpdate(**sample_notification_settings_data)
        settings = crud.create_or_update_notification_settings(db_session, settings_update)

        assert settings.email == sample_notification_settings_data["email"]
        assert settings.email_enabled == sample_notification_settings_data["email_enabled"]

    def test_update_notification_settings(self, db_session, sample_notification_settings):
        """Test updating notification settings."""
        settings_update = schemas.NotificationSettingsUpdate(
            email="new@example.com",
            discord_enabled=True,
            discord_webhook_url="https://discord.com/webhook/123"
        )
        settings = crud.create_or_update_notification_settings(db_session, settings_update)

        assert settings.email == "new@example.com"
        assert settings.discord_enabled is True
        assert settings.discord_webhook_url == "https://discord.com/webhook/123"

    def test_update_notification_settings_normalizes_empty_optional_values(self, db_session, sample_notification_settings):
        """Test empty optional notification fields are normalized to None."""
        settings_update = schemas.NotificationSettingsUpdate(
            email="   ",
            discord_webhook_url="",
            discord_enabled=True,
            email_enabled=False,
        )

        settings = crud.create_or_update_notification_settings(db_session, settings_update)

        assert settings.email is None
        assert settings.discord_webhook_url is None

    def test_get_notification_settings_normalizes_legacy_blank_values(self, db_session):
        """Test legacy blank strings in DB are normalized when reading settings."""
        legacy_settings = NotificationSettings(
            email="",
            is_enabled=True,
            email_enabled=False,
            discord_enabled=True,
            discord_webhook_url="  ",
        )
        db_session.add(legacy_settings)
        db_session.commit()

        settings = crud.get_notification_settings(db_session)

        assert settings is not None
        assert settings.email is None
        assert settings.discord_webhook_url is None


class TestUserCRUD:
    """Tests CRUD for users."""

    def test_create_user(self, db_session):
        """Test creating user."""
        user = crud.create_user(db_session, "newuser", "hashedpassword123")

        assert user.username == "newuser"
        assert user.hashed_password == "hashedpassword123"
        assert user.is_active is True

    def test_get_user_by_username(self, db_session, sample_user):
        """Test retrieving user po name."""
        user = crud.get_user_by_username(db_session, sample_user.username)

        assert user is not None
        assert user.username == sample_user.username

    def test_get_user_by_username_not_found(self, db_session):
        """Test retrieving non-existent user."""
        user = crud.get_user_by_username(db_session, "nonexistent")

        assert user is None

    def test_update_user_username(self, db_session, sample_user):
        """Test updating name user."""
        updated_user = crud.update_user_username(db_session, sample_user, "updated_user")

        assert updated_user.username == "updated_user"
        assert crud.get_user_by_username(db_session, "updated_user") is not None

    def test_update_user_password(self, db_session, sample_user):
        """Test updating password user."""
        updated_user = crud.update_user_password(db_session, sample_user, "new_hashed_password")

        assert updated_user.hashed_password == "new_hashed_password"

