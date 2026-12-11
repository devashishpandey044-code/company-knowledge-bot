"""Small helpers shared by integration tests."""

import uuid

from fastapi.testclient import TestClient

PASSWORD = "test-password-123"
SIGNUP_URL = "/api/v1/auth/signup"
LOGIN_URL = "/api/v1/auth/login"
REFRESH_URL = "/api/v1/auth/refresh"
LOGOUT_URL = "/api/v1/auth/logout"
ME_URL = "/api/v1/auth/me"


def unique_email(prefix: str = "user") -> str:
    """A new email every time, so tests never clash with each other."""
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


def signup(
    client: TestClient, *, email: str | None = None, org_name: str = "Test Org"
) -> dict[str, str]:
    """Sign up a new user + organization and return the tokens."""
    response = client.post(
        SIGNUP_URL,
        json={
            "email": email or unique_email(),
            "password": PASSWORD,
            "full_name": "Test User",
            "organization_name": org_name,
        },
    )
    assert response.status_code == 201, response.text
    tokens: dict[str, str] = response.json()
    return tokens


def auth_header(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}
