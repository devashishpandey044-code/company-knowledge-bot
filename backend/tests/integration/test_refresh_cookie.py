"""The refresh token cookie: httpOnly, strict, and enough on its own to refresh or log out."""

import pytest
from fastapi.testclient import TestClient

from app.core.refresh_cookie import REFRESH_COOKIE
from tests.integration.helpers import (
    LOGIN_URL,
    LOGOUT_URL,
    PASSWORD,
    REFRESH_URL,
    signup,
    unique_email,
)

pytestmark = pytest.mark.integration


def _login(client: TestClient, email: str) -> None:
    client.cookies.clear()
    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200


def test_login_sets_a_safe_refresh_cookie(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)
    client.cookies.clear()

    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})

    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith(f"{REFRESH_COOKIE}=")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie


def test_the_cookie_alone_is_enough_to_refresh(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)
    _login(client, email)

    response = client.post(REFRESH_URL)  # no body: the browser only sends the cookie

    assert response.status_code == 200
    assert response.json()["access_token"]


def test_logout_with_the_cookie_cancels_it(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)
    _login(client, email)
    old_cookie = client.cookies.get(REFRESH_COOKIE)
    assert old_cookie

    assert client.post(LOGOUT_URL).status_code == 204

    client.cookies.set(REFRESH_COOKIE, old_cookie, path="/api/v1/auth")
    assert client.post(REFRESH_URL).status_code == 401


def test_refresh_without_any_token_is_refused(client: TestClient) -> None:
    client.cookies.clear()
    assert client.post(REFRESH_URL).status_code == 401
