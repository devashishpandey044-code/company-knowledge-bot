"""Tests for password hashing and JWT tokens."""

import uuid
from datetime import timedelta

import pytest

from app.core.security import (
    InvalidTokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_is_hashed_not_stored_plain() -> None:
    hashed = hash_password("super-secret-123")
    assert hashed != "super-secret-123"
    assert hashed.startswith("$argon2")


def test_verify_password_accepts_right_and_rejects_wrong() -> None:
    hashed = hash_password("super-secret-123")
    assert verify_password("super-secret-123", hashed) is True
    assert verify_password("wrong-password", hashed) is False


def test_access_token_round_trip() -> None:
    user_id, org_id = uuid.uuid4(), uuid.uuid4()
    token = create_access_token(user_id, org_id, "owner")
    payload = decode_token(token, expected_type="access")
    assert payload["sub"] == str(user_id)
    assert payload["org"] == str(org_id)
    assert payload["role"] == "owner"


def test_expired_token_is_rejected() -> None:
    token = create_access_token(uuid.uuid4(), uuid.uuid4(), "member", timedelta(seconds=-1))
    with pytest.raises(InvalidTokenError):
        decode_token(token, expected_type="access")


def test_refresh_token_returns_its_id_and_expiry() -> None:
    token, jti, expires_at = create_refresh_token(uuid.uuid4(), uuid.uuid4())
    payload = decode_token(token, expected_type="refresh")
    assert payload["jti"] == jti
    assert expires_at is not None


def test_refresh_token_cannot_be_used_as_access_token() -> None:
    token, _, _ = create_refresh_token(uuid.uuid4(), uuid.uuid4())
    with pytest.raises(InvalidTokenError):
        decode_token(token, expected_type="access")
