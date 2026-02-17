"""
Unit tests for schemas Pydantic.
"""

import pytest
from datetime import time, datetime
from pydantic import ValidationError
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import schemas


class TestCameraSchemas:
    """Tests schemas camera."""

    def test_camera_create_valid(self):
        """Test creating valid schema camera."""
        camera = schemas.CameraCreate(
            camera_id="test-cam-1",
            name="Test camera",
            url="rtsp://192.168.1.1/stream"
        )

        assert camera.camera_id == "test-cam-1"
        assert camera.name == "Test camera"
        assert camera.model == "yolov8n.pt"
        assert camera.is_active is True

    def test_camera_create_with_all_fields(self):
        """Test creating camera ze wszystkimi polami."""
        camera = schemas.CameraCreate(
            camera_id="test-cam-2",
            name="Advanced camera",
            url="rtsp://192.168.1.2/stream",
            model="yolov8s.pt",
            is_active=False,
            detection_zones=[
                schemas.DetectionZone(
                    points=[
                        schemas.DetectionZonePoint(x=0.1, y=0.1),
                        schemas.DetectionZonePoint(x=0.9, y=0.1),
                        schemas.DetectionZonePoint(x=0.9, y=0.9),
                        schemas.DetectionZonePoint(x=0.1, y=0.9),
                    ]
                )
            ]
        )

        assert camera.model == "yolov8s.pt"
        assert camera.is_active is False
        assert len(camera.detection_zones) == 1

    def test_camera_create_empty_camera_id(self):
        """Test error with empty camera_id."""
        with pytest.raises(ValidationError):
            schemas.CameraCreate(
                camera_id="",
                name="Test",
                url="rtsp://test"
            )

    def test_camera_create_empty_name(self):
        """Test error with empty name."""
        with pytest.raises(ValidationError):
            schemas.CameraCreate(
                camera_id="test",
                name="",
                url="rtsp://test"
            )

    def test_camera_update_partial(self):
        """Test partial updating camera."""
        update = schemas.CameraUpdate(name="New name")

        assert update.name == "New name"
        assert update.url is None
        assert update.is_active is None

    def test_camera_status_schema(self):
        """Test schema statusu camera."""
        status = schemas.CameraStatus(
            status="online",
            camera_id="cam-1",
            camera_url="rtsp://test",
            message="Camera is operational"
        )

        assert status.status == "online"
        assert status.message == "Camera is operational"


class TestRuleSchemas:
    """Tests schemas rules."""

    def test_rule_create_valid(self):
        """Test creating valid schema rule."""
        rule = schemas.RuleCreate(
            name="Detect people",
            object_category="people",
            camera_id="cam-1",
            time_start=time(8, 0),
            time_end=time(18, 0)
        )

        assert rule.name == "Detect people"
        assert rule.min_confidence == 0.5
        assert rule.min_objects == 1
        assert rule.is_active is True

    def test_rule_create_with_custom_values(self):
        """Test creating rule with custom values."""
        rule = schemas.RuleCreate(
            name="Detect vehicles",
            object_category="vehicles",
            camera_id="cam-2",
            time_start=time(6, 0),
            time_end=time(22, 0),
            min_confidence=0.8,
            min_objects=2,
            is_active=False
        )

        assert rule.min_confidence == 0.8
        assert rule.min_objects == 2
        assert rule.is_active is False

    def test_rule_create_normalizes_category_alias(self):
        """Test normalization of a supported category alias."""
        rule = schemas.RuleCreate(
            name="Detect people",
            object_category="person",
            camera_id="cam-1",
            time_start=time(8, 0),
            time_end=time(18, 0)
        )

        assert rule.object_category == "people"

    def test_rule_create_invalid_confidence_too_high(self):
        """Test error with too high confidence threshold."""
        with pytest.raises(ValidationError):
            schemas.RuleCreate(
                name="Test",
                object_category="test",
                camera_id="cam",
                time_start=time(0, 0),
                time_end=time(23, 59),
                min_confidence=1.5
            )

    def test_rule_create_invalid_confidence_negative(self):
        """Test error with negative confidence threshold."""
        with pytest.raises(ValidationError):
            schemas.RuleCreate(
                name="Test",
                object_category="test",
                camera_id="cam",
                time_start=time(0, 0),
                time_end=time(23, 59),
                min_confidence=-0.1
            )

    def test_rule_create_invalid_min_objects(self):
        """Test error with too low number of objects."""
        with pytest.raises(ValidationError):
            schemas.RuleCreate(
                name="Test",
                object_category="test",
                camera_id="cam",
                time_start=time(0, 0),
                time_end=time(23, 59),
                min_objects=0
            )

    def test_rule_update_partial(self):
        """Test partial updating rule."""
        update = schemas.RuleUpdate(min_confidence=0.9)

        assert update.min_confidence == 0.9
        assert update.name is None
        assert update.is_active is None

    def test_rule_update_normalizes_category_alias(self):
        """Test normalization of category alias in update payload."""
        update = schemas.RuleUpdate(object_category="animal")

        assert update.object_category == "animals"


class TestEventSchemas:
    """Tests schemas events."""

    def test_event_create_valid(self):
        """Test creating valid schema event."""
        event = schemas.EventCreate(
            object_class="person",
            camera_id="cam-1"
        )

        assert event.object_class == "person"
        assert event.details is None

    def test_event_create_with_details(self):
        """Test creating event with details."""
        details = {
            "confidence": 0.95,
            "bbox": [100, 200, 300, 400],
            "frame_base64": "abc123"
        }
        event = schemas.EventCreate(
            object_class="car",
            camera_id="cam-2",
            details=details
        )

        assert event.details == details
        assert event.details["confidence"] == 0.95

    def test_event_create_empty_object_class(self):
        """Test error with empty object class."""
        with pytest.raises(ValidationError):
            schemas.EventCreate(
                object_class="",
                camera_id="cam-1"
            )


class TestNotificationSchemas:
    """Tests schemas notifications."""

    def test_notification_request_valid(self):
        """Test creating valid request notification."""
        notification = schemas.NotificationRequest(
            object_class="person",
            camera_id="cam-1"
        )

        assert notification.object_class == "person"
        assert notification.details is None

    def test_notification_response_valid(self):
        """Test creating a valid notification response."""
        response = schemas.NotificationResponse(
            success=True,
            message="Event recorded",
            event_id=123
        )

        assert response.success is True
        assert response.event_id == 123

    def test_notification_settings_update(self):
        """Test schema updating notification settings."""
        settings = schemas.NotificationSettingsUpdate(
            email="test@example.com",
            email_enabled=True,
            discord_enabled=True,
            discord_webhook_url="https://discord.com/webhook/123"
        )

        assert settings.email == "test@example.com"
        assert settings.email_enabled is True
        assert settings.discord_enabled is True


class TestUserSchemas:
    """Tests schemas users."""

    def test_user_login_valid(self):
        """Test valid schema login."""
        login = schemas.UserLogin(
            username="admin",
            password="secretpassword"
        )

        assert login.username == "admin"
        assert login.password == "secretpassword"

    def test_user_login_empty_username(self):
        """Test error with empty name user."""
        with pytest.raises(ValidationError):
            schemas.UserLogin(
                username="",
                password="password"
            )

    def test_user_login_empty_password(self):
        """Test error with empty password."""
        with pytest.raises(ValidationError):
            schemas.UserLogin(
                username="admin",
                password=""
            )

    def test_token_schema(self):
        """Test schema token."""
        token = schemas.Token(
            access_token="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
        )

        assert token.access_token.startswith("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")
        assert token.token_type == "bearer"

    def test_username_update_request_valid(self):
        """Test valid schema change name user."""
        payload = schemas.UsernameUpdateRequest(
            new_username="updated_user",
            current_password="current-password"
        )

        assert payload.new_username == "updated_user"
        assert payload.current_password == "current-password"

    def test_password_update_request_rejects_same_password(self):
        """Test error when new password is the same as current."""
        with pytest.raises(ValidationError):
            schemas.PasswordUpdateRequest(
                current_password="same-password",
                new_password="same-password"
            )

    def test_username_update_response_valid(self):
        """Test schema response po zmianie name user."""
        response = schemas.UsernameUpdateResponse(
            username="new_admin",
            access_token="token-value",
            token_type="bearer"
        )

        assert response.username == "new_admin"
        assert response.access_token == "token-value"


class TestDetectionZoneSchemas:
    """Tests schemas detection zones."""

    def test_detection_zone_point_valid(self):
        """Test valid detection zone point."""
        point = schemas.DetectionZonePoint(x=0.5, y=0.5)

        assert point.x == 0.5
        assert point.y == 0.5

    def test_detection_zone_point_boundary_values(self):
        """Test boundary values point."""
        point_min = schemas.DetectionZonePoint(x=0.0, y=0.0)
        point_max = schemas.DetectionZonePoint(x=1.0, y=1.0)

        assert point_min.x == 0.0
        assert point_max.x == 1.0

    def test_detection_zone_point_invalid_x_too_high(self):
        """Test error with too large values x."""
        with pytest.raises(ValidationError):
            schemas.DetectionZonePoint(x=1.5, y=0.5)

    def test_detection_zone_point_invalid_y_negative(self):
        """Test error with negative values y."""
        with pytest.raises(ValidationError):
            schemas.DetectionZonePoint(x=0.5, y=-0.1)

    def test_detection_zone_valid(self):
        """Test valid detection zone schema."""
        zone = schemas.DetectionZone(
            points=[
                schemas.DetectionZonePoint(x=0.2, y=0.2),
                schemas.DetectionZonePoint(x=0.8, y=0.2),
                schemas.DetectionZonePoint(x=0.8, y=0.8),
                schemas.DetectionZonePoint(x=0.2, y=0.8),
            ]
        )

        assert len(zone.points) == 4


class TestAIModelInfoSchema:
    """Tests schema informacji o modelu AI."""

    def test_ai_model_info_valid(self):
        """Test valid schema informacji o modelu."""
        model_info = schemas.AIModelInfo(
            filename="yolov8n.pt",
            name="YOLOv8 Nano",
            size="nano",
            description="Najszybszy model YOLO",
            exists=True
        )

        assert model_info.filename == "yolov8n.pt"
        assert model_info.size == "nano"
        assert model_info.exists is True

    def test_ai_model_info_not_exists(self):
        """Test schema for non-existent modelu."""
        model_info = schemas.AIModelInfo(
            filename="yolov8x.pt",
            name="YOLOv8 XLarge",
            size="xlarge",
            description="Largest model",
            exists=False
        )

        assert model_info.exists is False

