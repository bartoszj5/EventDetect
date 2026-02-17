"""SQLAlchemy models for EventDetect."""

from sqlalchemy import Column, Integer, String, Boolean, DateTime, Time, JSON, Float, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base

class Rule(Base):
    """Detection rule model."""

    __tablename__ = "rules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    object_category = Column(String, nullable=False)
    camera_id = Column(String, ForeignKey("cameras.camera_id"), nullable=False)
    time_start = Column(Time, nullable=False)
    time_end = Column(Time, nullable=False)
    min_confidence = Column(Float, default=0.5, nullable=False)
    min_objects = Column(Integer, default=1, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    camera = relationship("Camera", back_populates="rules")

class Event(Base):
    """Event detected by the system."""

    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    object_class = Column(String, nullable=False)
    camera_id = Column(String, ForeignKey("cameras.camera_id"), nullable=False)
    details = Column(JSON, nullable=True)

    camera = relationship("Camera", back_populates="events")

class Camera(Base):
    """Camera configuration model."""

    __tablename__ = "cameras"

    camera_id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False)
    url = Column(String, nullable=False)
    model = Column(String, nullable=False, default="yolov8n.pt")
    detection_zones = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    rules = relationship("Rule", back_populates="camera")
    events = relationship("Event", back_populates="camera")

class NotificationSettings(Base):
    """Notification settings model."""

    __tablename__ = "notification_settings"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, nullable=True, unique=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    email_enabled = Column(Boolean, default=False, nullable=False)
    discord_enabled = Column(Boolean, default=False, nullable=False)
    discord_webhook_url = Column(String, nullable=True)

class User(Base):
    """User account model."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, nullable=False, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
