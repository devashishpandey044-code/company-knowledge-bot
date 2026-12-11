"""Random invite tokens. Only their SHA-256 hash is stored in the database."""

import hashlib
import secrets


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def generate_invite_token() -> tuple[str, str]:
    """Returns (token to send to the invitee, hash to store in the database)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)
