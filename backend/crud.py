"""
CRUD operations for EventDetect
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc
from models import Rule, Event, NotificationSettings, Camera, User
from schemas import RuleCreate, RuleUpdate, EventCreate, NotificationSettingsCreate, NotificationSettingsUpdate, CameraCreate, CameraUpdate


def _normalize_optional_notification_field(value: Optional[str]) -> Optional[str]:
    """Normalize optional notification text fields.

    Converts empty or whitespace-only strings to None and trims non-empty values.
    """
    if value is None:
        return None
    if isinstance(value, str):
        normalized_value = value.strip()
        return normalized_value or None
    return value

def get_rule(db: Session, rule_id: int) -> Optional[Rule]:
    """Get rule by ID."""
    return db.query(Rule).filter(Rule.id == rule_id).first()

def get_rules(db: Session, skip: int = 0, limit: int = 100) -> List[Rule]:
    """Get rules list."""
    return db.query(Rule).offset(skip).limit(limit).all()

def get_active_rules(db: Session) -> List[Rule]:
    """Get active rules only."""
    return db.query(Rule).filter(Rule.is_active == True).all()

def create_rule(db: Session, rule: RuleCreate) -> Rule:
    """Create new rule."""
    db_rule = Rule(**rule.model_dump())
    db.add(db_rule)
    db.commit()
    db.refresh(db_rule)
    return db_rule

def update_rule(db: Session, rule_id: int, rule_update: RuleUpdate) -> Optional[Rule]:
    """Update existing rule."""
    db_rule = get_rule(db, rule_id)
    if not db_rule:
        return None

    update_data = rule_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_rule, field, value)

    db.commit()
    db.refresh(db_rule)
    return db_rule

def delete_rule(db: Session, rule_id: int) -> bool:
    """Delete rule."""
    db_rule = get_rule(db, rule_id)
    if not db_rule:
        return False

    db.delete(db_rule)
    db.commit()
    return True

def get_event(db: Session, event_id: int) -> Optional[Event]:
    """Get event by ID."""
    return db.query(Event).filter(Event.id == event_id).first()

def get_events(db: Session, skip: int = 0, limit: int = 20) -> List[Event]:
    """Get events list (newest first)."""
    return db.query(Event).order_by(desc(Event.timestamp)).offset(skip).limit(limit).all()

def get_events_count(db: Session) -> int:
    """Get total number of events."""
    return db.query(Event).count()

def create_event(db: Session, event: EventCreate) -> Event:
    """Create new event."""
    db_event = Event(**event.model_dump())
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    return db_event

def get_events_by_camera(db: Session, camera_id: str, limit: int = 20) -> List[Event]:
    """Get events for a specific camera."""
    return (db.query(Event)
            .filter(Event.camera_id == camera_id)
            .order_by(desc(Event.timestamp))
            .limit(limit)
            .all())

def get_events_by_object_class(db: Session, object_class: str, limit: int = 20) -> List[Event]:
    """Get events for a specific object class."""
    return (db.query(Event)
            .filter(Event.object_class == object_class)
            .order_by(desc(Event.timestamp))
            .limit(limit)
            .all())

def get_notification_settings(db: Session) -> Optional[NotificationSettings]:
    """Get notification settings."""
    db_settings = db.query(NotificationSettings).first()
    if db_settings is None:
        return None

    email_normalized = _normalize_optional_notification_field(db_settings.email)
    webhook_normalized = _normalize_optional_notification_field(db_settings.discord_webhook_url)

    has_legacy_blank_values = (
        db_settings.email != email_normalized
        or db_settings.discord_webhook_url != webhook_normalized
    )
    if has_legacy_blank_values:
        db_settings.email = email_normalized
        db_settings.discord_webhook_url = webhook_normalized
        db.commit()
        db.refresh(db_settings)

    return db_settings

def create_or_update_notification_settings(db: Session, settings: NotificationSettingsUpdate) -> NotificationSettings:
    """Create or update notification settings."""
    update_data = settings.model_dump(exclude_unset=True)
    for optional_field in ("email", "discord_webhook_url"):
        if optional_field in update_data:
            update_data[optional_field] = _normalize_optional_notification_field(update_data[optional_field])

    db_settings = get_notification_settings(db)
    if db_settings:
        for field, value in update_data.items():
            setattr(db_settings, field, value)
    else:
        db_settings = NotificationSettings(**update_data)
        db.add(db_settings)
    db.commit()
    db.refresh(db_settings)
    return db_settings

def get_camera(db: Session, camera_id: str) -> Optional[Camera]:
    """Get camera by camera_id."""
    return db.query(Camera).filter(Camera.camera_id == camera_id).first()

def get_camera_by_id(db: Session, camera_id: str) -> Optional[Camera]:
    """Get camera by camera_id."""
    return db.query(Camera).filter(Camera.camera_id == camera_id).first()

def get_cameras(db: Session, skip: int = 0, limit: int = 100) -> List[Camera]:
    """Get all cameras."""
    return db.query(Camera).offset(skip).limit(limit).all()

def get_active_cameras(db: Session) -> List[Camera]:
    """Get active cameras only."""
    return db.query(Camera).filter(Camera.is_active == True).all()

def create_camera(db: Session, camera: CameraCreate) -> Camera:
    """Create new camera."""
    db_camera = Camera(**camera.model_dump())
    db.add(db_camera)
    db.commit()
    db.refresh(db_camera)
    return db_camera

def update_camera(db: Session, camera_id: str, camera_update: CameraUpdate) -> Optional[Camera]:
    """Update existing camera."""
    db_camera = get_camera(db, camera_id)
    if not db_camera:
        return None

    update_data = camera_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_camera, field, value)

    db.commit()
    db.refresh(db_camera)
    return db_camera

def get_camera_related_data(db: Session, camera_id: str) -> dict:
    """Check related data for camera."""
    rules_count = db.query(Rule).filter(Rule.camera_id == camera_id).count()
    events_count = db.query(Event).filter(Event.camera_id == camera_id).count()

    return {
        "rules_count": rules_count,
        "events_count": events_count,
        "has_related_data": rules_count > 0 or events_count > 0
    }

def delete_camera(db: Session, camera_id: str, delete_events: bool = False) -> bool:
    """Delete camera."""
    db_camera = get_camera(db, camera_id)
    if not db_camera:
        return False

    if delete_events:
        db.query(Event).filter(Event.camera_id == camera_id).delete()

    db.delete(db_camera)
    db.commit()
    return True

def get_user_by_username(db: Session, username: str) -> Optional[User]:
    """Get user by username."""
    return db.query(User).filter(User.username == username).first()

def create_user(db: Session, username: str, hashed_password: str) -> User:
    """Create new user."""
    db_user = User(username=username, hashed_password=hashed_password)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def update_user_username(db: Session, user: User, new_username: str) -> User:
    """Update user's username."""
    user.username = new_username
    db.commit()
    db.refresh(user)
    return user

def update_user_password(db: Session, user: User, hashed_password: str) -> User:
    """Update user's password hash."""
    user.hashed_password = hashed_password
    db.commit()
    db.refresh(user)
    return user

