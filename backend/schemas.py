"""
Pydantic schemas for EventDetect
"""

from datetime import datetime, time
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field, field_validator, model_validator

from object_categories import OBJECT_CATEGORIES, normalize_category


ALLOWED_OBJECT_CATEGORIES = set(OBJECT_CATEGORIES.keys())

class DetectionZonePoint(BaseModel):
    """Point in a detection zone."""
    x: float = Field(..., ge=0.0, le=1.0)
    y: float = Field(..., ge=0.0, le=1.0)

class DetectionZone(BaseModel):
    """Detection zone represented as polygon."""
    points: List[DetectionZonePoint]

class CameraBase(BaseModel):
    """Base schema for camera."""
    camera_id: str = Field(..., min_length=1, max_length=50)
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., min_length=1, max_length=500)
    model: str = Field("yolov8n.pt", min_length=1, max_length=100)
    detection_zones: Optional[List[DetectionZone]] = None
    is_active: bool = True

class CameraCreate(CameraBase):
    """Schema for creating camera."""
    pass

class CameraUpdate(BaseModel):
    """Schema for updating camera."""
    camera_id: Optional[str] = Field(None, min_length=1, max_length=50)
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    url: Optional[str] = Field(None, min_length=1, max_length=500)
    model: Optional[str] = Field(None, min_length=1, max_length=100)
    detection_zones: Optional[List[DetectionZone]] = None
    is_active: Optional[bool] = None

class Camera(CameraBase):
    """Schema returned for camera."""
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class CameraStatus(BaseModel):
    """Schema for camera status."""
    status: str
    camera_id: str
    camera_url: str
    message: str

class CameraRelatedData(BaseModel):
    """Schema for camera related-data information."""
    rules_count: int
    events_count: int
    has_related_data: bool

class RuleBase(BaseModel):
    """Base schema for rule."""
    name: str = Field(..., min_length=1, max_length=100)
    object_category: str = Field(..., min_length=1, max_length=50)
    camera_id: str = Field(..., min_length=1, max_length=50)
    time_start: time
    time_end: time
    min_confidence: float = Field(0.5, ge=0.0, le=1.0)
    min_objects: int = Field(1, ge=1)
    is_active: bool = True

    @field_validator("object_category")
    @classmethod
    def normalize_object_category(cls, value: str) -> str:
        canonical = normalize_category(value)
        if canonical not in ALLOWED_OBJECT_CATEGORIES:
            raise ValueError(f"Unsupported object category: {value}")
        return canonical

class RuleCreate(RuleBase):
    """Schema for creating rule."""
    pass

class RuleUpdate(BaseModel):
    """Schema for updating rule."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    object_category: Optional[str] = Field(None, min_length=1, max_length=50)
    camera_id: Optional[str] = Field(None, min_length=1, max_length=50)
    time_start: Optional[time] = None
    time_end: Optional[time] = None
    min_confidence: Optional[float] = Field(None, ge=0.0, le=1.0)
    min_objects: Optional[int] = Field(None, ge=1)
    is_active: Optional[bool] = None

    @field_validator("object_category")
    @classmethod
    def normalize_object_category(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        canonical = normalize_category(value)
        if canonical not in ALLOWED_OBJECT_CATEGORIES:
            raise ValueError(f"Unsupported object category: {value}")
        return canonical

class Rule(RuleBase):
    """Schema returned for rule."""
    id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class EventBase(BaseModel):
    """Base schema for event."""
    object_class: str = Field(..., min_length=1, max_length=50)
    camera_id: str = Field(..., min_length=1, max_length=50)
    details: Optional[Dict[str, Any]] = None

class EventCreate(EventBase):
    """Schema for creating event."""
    pass

class Event(EventBase):
    """Schema returned for event."""
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True

class EventCountResponse(BaseModel):
    """Schema returned for total events count."""
    total: int

class NotificationRequest(BaseModel):
    """Schema for notify request from AI Processor."""
    object_class: str = Field(..., min_length=1, max_length=50)
    camera_id: str = Field(..., min_length=1, max_length=50)
    details: Optional[Dict[str, Any]] = None

class NotificationResponse(BaseModel):
    """Schema for notify response."""
    success: bool
    message: str
    event_id: Optional[int] = None

class AIModelInfo(BaseModel):
    """Schema for AI model info."""
    filename: str = Field(..., min_length=1, max_length=100)
    name: str = Field(..., min_length=1, max_length=100)
    size: str = Field(..., min_length=1, max_length=20)
    description: str = Field(..., min_length=1)
    exists: bool = True

class NotificationSettingsBase(BaseModel):
    """Base schema for notification settings."""
    email: Optional[str] = Field(None, min_length=1, max_length=100)
    is_enabled: bool = True
    email_enabled: bool = False
    discord_enabled: bool = False
    discord_webhook_url: Optional[str] = Field(None, min_length=1, max_length=2000)

class NotificationSettingsCreate(NotificationSettingsBase):
    """Schema for creating notification settings."""
    pass

class NotificationSettingsUpdate(BaseModel):
    """Schema for updating notification settings."""
    email: Optional[str] = None
    is_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    discord_enabled: Optional[bool] = None
    discord_webhook_url: Optional[str] = None

class NotificationSettings(NotificationSettingsBase):
    """Schema returned for notification settings."""
    id: int

    class Config:
        from_attributes = True

class UserLogin(BaseModel):
    """Schema for user login."""
    username: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=1, max_length=100)

class Token(BaseModel):
    """Schema for access token."""
    access_token: str
    token_type: str = "bearer"

class TokenData(BaseModel):
    """Schema for token payload."""
    username: Optional[str] = None

class AccountProfile(BaseModel):
    """Schema returned for authenticated user profile."""
    username: str

class UsernameUpdateRequest(BaseModel):
    """Schema for username change request."""
    new_username: str = Field(..., min_length=1, max_length=50)
    current_password: str = Field(..., min_length=1, max_length=100)

class PasswordUpdateRequest(BaseModel):
    """Schema for password change request."""
    current_password: str = Field(..., min_length=1, max_length=100)
    new_password: str = Field(..., min_length=8, max_length=100)

    @model_validator(mode="after")
    def passwords_must_be_different(self):
        if self.current_password == self.new_password:
            raise ValueError("New password must be different from current password")
        return self

class UsernameUpdateResponse(Token):
    """Schema returned after successful username update."""
    username: str

class MessageResponse(BaseModel):
    """Generic success response with message."""
    message: str
