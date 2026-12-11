"""The /me endpoint must reject requests without a valid access token."""

import uuid

from fastapi.testclient import TestClient

from app.core.security import create_refresh_token
from app.main import app

client = TestClient(app)


def test_me_without_token_is_401() -> None:
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_garbage_token_is_401() -> None:
    response = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert response.status_code == 401


def test_me_with_refresh_token_instead_of_access_token_is_401() -> None:
    refresh_token, _, _ = create_refresh_token(uuid.uuid4(), uuid.uuid4())
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {refresh_token}"})
    assert response.status_code == 401
