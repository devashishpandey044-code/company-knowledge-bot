"""Rate limiting: password guessing and request floods get blocked with 429."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.integration.helpers import LOGIN_URL, PASSWORD, signup, unique_email

pytestmark = pytest.mark.integration


def _login(client: TestClient, email: str, password: str) -> int:
    return client.post(LOGIN_URL, json={"email": email, "password": password}).status_code


def test_five_failed_logins_lock_the_account(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)

    for _ in range(5):
        assert _login(client, email, "wrong-password") == 401

    # Even the CORRECT password is refused now: the account is locked for a while
    locked = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0


def test_a_successful_login_resets_the_failure_count(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)

    for _ in range(4):
        assert _login(client, email, "wrong-password") == 401
    assert _login(client, email, PASSWORD) == 200  # resets the counter

    for _ in range(4):
        assert _login(client, email, "wrong-password") == 401
    assert _login(client, email, PASSWORD) == 200  # still not locked


def test_one_ip_cannot_flood_the_auth_endpoints(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Temporarily lower the limit for this test only (monkeypatch restores it afterwards)
    monkeypatch.setattr(get_settings(), "auth_requests_per_ip_per_minute", 3)

    statuses = [_login(client, unique_email(), "any-password") for _ in range(5)]

    assert statuses[-1] == 429
