"""Password hashing (argon2) and JWT token creation/checking."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_password_hasher = PasswordHasher()


# ---------- Passwords ----------
def hash_password(password: str) -> str:
    """Turn a plain password into an argon2 hash (one-way)."""
    return _password_hasher.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    """Check a plain password against a stored hash."""
    try:
        return _password_hasher.verify(hashed_password, password)
    except (VerificationError, InvalidHashError):
        return False


# ---------- Tokens ----------
class InvalidTokenError(Exception):
    """Raised when a token is expired, fake or the wrong type."""


def _create_token(claims: dict[str, Any], expires_delta: timedelta) -> tuple[str, str, datetime]:
    """Create a signed token. Returns (token, jti, expires_at)."""
    settings = get_settings()
    now = datetime.now(UTC)
    jti = uuid.uuid4().hex
    expires_at = now + expires_delta
    payload = {**claims, "iat": now, "exp": expires_at, "jti": jti}
    token = jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def create_access_token(
    user_id: uuid.UUID, org_id: uuid.UUID, role: str, expires_delta: timedelta | None = None
) -> str:
    settings = get_settings()
    token, _, _ = _create_token(
        {"sub": str(user_id), "org": str(org_id), "role": role, "type": "access"},
        expires_delta or timedelta(minutes=settings.access_token_minutes),
    )
    return token


def create_refresh_token(
    user_id: uuid.UUID, org_id: uuid.UUID, expires_delta: timedelta | None = None
) -> tuple[str, str, datetime]:
    """Returns (token, jti, expires_at). The jti is saved so the token can be revoked."""
    settings = get_settings()
    return _create_token(
        {"sub": str(user_id), "org": str(org_id), "type": "refresh"},
        expires_delta or timedelta(days=settings.refresh_token_days),
    )


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Check the signature, expiry and type of a token, and return its contents."""
    settings = get_settings()
    try:
        payload: dict[str, Any] = jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidTokenError(str(exc)) from exc
    if payload.get("type") != expected_type:
        raise InvalidTokenError("Wrong token type")
    return payload
