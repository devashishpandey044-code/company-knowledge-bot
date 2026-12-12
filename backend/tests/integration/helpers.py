"""Small helpers shared by integration tests."""

import json
import uuid
from typing import Any

from fastapi.testclient import TestClient

from tests.factories import make_pdf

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


INVITES_URL = "/api/v1/invites"
ACCEPT_INVITE_URL = "/api/v1/invites/accept"
MEMBERS_URL = "/api/v1/members"


def create_invite(
    client: TestClient, admin_access_token: str, *, email: str, role: str = "member"
) -> dict[str, str]:
    response = client.post(
        INVITES_URL, json={"email": email, "role": role}, headers=auth_header(admin_access_token)
    )
    assert response.status_code == 201, response.text
    invite: dict[str, str] = response.json()
    return invite


def accept_invite(
    client: TestClient, token: str, *, full_name: str = "Invited User"
) -> dict[str, str]:
    response = client.post(
        ACCEPT_INVITE_URL, json={"token": token, "password": PASSWORD, "full_name": full_name}
    )
    assert response.status_code == 201, response.text
    tokens: dict[str, str] = response.json()
    return tokens


DOCUMENTS_URL = "/api/v1/documents"
SAMPLE_PDF = b"%PDF-1.4\n% sample test document\n"


def upload(
    client: TestClient,
    access_token: str,
    *,
    filename: str = "handbook.pdf",
    data: bytes | None = None,
    content_type: str = "application/pdf",
) -> Any:
    """Upload a file. By default a small, UNIQUE fake PDF (so tests never clash as duplicates)."""
    body = data if data is not None else make_pdf([f"Sample document {uuid.uuid4().hex}"])
    return client.post(
        DOCUMENTS_URL,
        files={"file": (filename, body, content_type)},
        headers=auth_header(access_token),
    )


CONVERSATIONS_URL = "/api/v1/conversations"


def parse_sse(text: str) -> list[tuple[str, dict[str, Any]]]:
    """Turn a Server-Sent Events stream back into (event, data) pairs."""
    events: list[tuple[str, dict[str, Any]]] = []
    for block in text.strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.splitlines())
        events.append((fields["event"], json.loads(fields["data"])))
    return events
