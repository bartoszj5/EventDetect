"""
Unit tests for module security.
"""

import pytest
from datetime import timedelta
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

import security


class TestPasswordHashing:
    """Tests hashing passwords."""

    def test_get_password_hash(self):
        """Test creating hash password."""
        password = "secretpassword123"
        hashed = security.get_password_hash(password)

        assert hashed is not None
        assert hashed != password
        assert len(hashed) > 0

    def test_get_password_hash_different_each_time(self):
        """Test that hash is different for each invocation (salt)."""
        password = "secretpassword123"
        hash1 = security.get_password_hash(password)
        hash2 = security.get_password_hash(password)

        assert hash1 != hash2

    def test_verify_password_correct(self):
        """Test verification valid password."""
        password = "secretpassword123"
        hashed = security.get_password_hash(password)

        assert security.verify_password(password, hashed) is True

    def test_verify_password_incorrect(self):
        """Test verification invalid password."""
        password = "secretpassword123"
        wrong_password = "wrongpassword456"
        hashed = security.get_password_hash(password)

        assert security.verify_password(wrong_password, hashed) is False

    def test_verify_password_empty(self):
        """Test verification pustego password."""
        password = "secretpassword123"
        hashed = security.get_password_hash(password)

        assert security.verify_password("", hashed) is False


class TestJWTTokens:
    """Tests tokens JWT."""

    def test_create_access_token(self):
        """Test creating token access."""
        data = {"sub": "testuser"}
        token = security.create_access_token(data)

        assert token is not None
        assert len(token) > 0
        assert "." in token

    def test_create_access_token_with_custom_expiry(self):
        """Test creating token with custom time expiration."""
        data = {"sub": "testuser"}
        expires_delta = timedelta(hours=1)
        token = security.create_access_token(data, expires_delta)

        assert token is not None

    def test_verify_token_valid(self):
        """Test verification valid token."""
        username = "testuser"
        data = {"sub": username}
        token = security.create_access_token(data)

        result = security.verify_token(token)

        assert result == username

    def test_verify_token_invalid(self):
        """Test verification nievalid token."""
        invalid_token = "invalid.token.here"

        result = security.verify_token(invalid_token)

        assert result is None

    def test_verify_token_expired(self):
        """Test verification expired token."""
        data = {"sub": "testuser"}
        expires_delta = timedelta(seconds=-1)
        token = security.create_access_token(data, expires_delta)

        result = security.verify_token(token)

        assert result is None

    def test_verify_token_without_sub(self):
        """Test verification token bez pola sub."""
        from jose import jwt
        from datetime import datetime, timedelta

        data = {"other_field": "value"}
        expire = datetime.utcnow() + timedelta(minutes=30)
        data["exp"] = expire
        token = jwt.encode(data, security.SECRET_KEY, algorithm=security.ALGORITHM)

        result = security.verify_token(token)

        assert result is None

    def test_verify_token_empty(self):
        """Test verification pustego token."""
        result = security.verify_token("")

        assert result is None

    def test_create_and_verify_roundtrip(self):
        """Test full cycle creating i verification token."""
        username = "admin_user"
        token = security.create_access_token({"sub": username})
        verified_username = security.verify_token(token)

        assert verified_username == username


class TestSecurityConstants:
    """Tests constants security."""

    def test_algorithm_defined(self):
        """Test that algorithm is defined."""
        assert security.ALGORITHM is not None
        assert security.ALGORITHM == "HS256"

    def test_token_expire_minutes_defined(self):
        """Test that time expiration token is defined."""
        assert security.ACCESS_TOKEN_EXPIRE_MINUTES is not None
        assert security.ACCESS_TOKEN_EXPIRE_MINUTES > 0

    def test_secret_key_defined(self):
        """Test that secret key is defined."""
        assert security.SECRET_KEY is not None
        assert len(security.SECRET_KEY) > 0
