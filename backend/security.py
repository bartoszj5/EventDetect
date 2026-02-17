"""Authentication and JWT helpers for the backend service."""

import logging
import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from passlib.context import CryptContext
from jose import JWTError, jwt

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
logger = logging.getLogger(__name__)

DEFAULT_SECRET_FILE = Path.home() / ".eventdetect" / "jwt_secret.key"


def _read_secret_from_file(secret_file: Path) -> Optional[str]:
    """Return persisted secret from disk, if available."""
    if not secret_file.exists():
        return None
    try:
        secret = secret_file.read_text(encoding="utf-8").strip()
        if secret:
            return secret
        logger.warning("JWT secret file is empty: %s", secret_file)
    except OSError as exc:
        logger.warning("Failed to read JWT secret file '%s': %s", secret_file, exc)
    return None


def _try_persist_secret(secret_file: Path, secret: str) -> bool:
    """Persist generated secret to disk, creating file only if it does not exist."""
    try:
        secret_file.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        logger.warning("Failed to create directory for JWT secret '%s': %s", secret_file, exc)
        return False

    try:
        with secret_file.open("x", encoding="utf-8") as file:
            file.write(secret)
    except FileExistsError:
        return False
    except OSError as exc:
        logger.warning("Failed to persist JWT secret to '%s': %s", secret_file, exc)
        return False

    try:
        os.chmod(secret_file, 0o600)
    except OSError:
        pass
    return True


def _load_or_create_secret_key() -> str:
    """Load JWT secret from env/file or generate a new one on first initialization."""
    env_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if env_secret:
        return env_secret

    configured_secret_file = os.getenv("JWT_SECRET_FILE", "").strip()
    secret_file = (
        Path(configured_secret_file).expanduser()
        if configured_secret_file
        else DEFAULT_SECRET_FILE
    )

    existing_secret = _read_secret_from_file(secret_file)
    if existing_secret:
        return existing_secret

    generated_secret = secrets.token_urlsafe(64)
    if _try_persist_secret(secret_file, generated_secret):
        logger.warning(
            "JWT_SECRET_KEY not set. Generated and persisted a new secret at '%s'.",
            secret_file,
        )
        return generated_secret

    existing_secret = _read_secret_from_file(secret_file)
    if existing_secret:
        return existing_secret

    logger.warning(
        "JWT_SECRET_KEY not set and secret could not be persisted to '%s'. "
        "Using in-memory secret that will change on restart.",
        secret_file,
    )
    return generated_secret


SECRET_KEY = _load_or_create_secret_key()

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Validate a plain-text password against a password hash."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a password using bcrypt."""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create a signed JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[str]:
    """Decode a JWT and return the username subject if valid."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
        return username
    except JWTError:
        return None
