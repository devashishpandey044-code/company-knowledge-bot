"""End-to-end authentication flow against a real Postgres database."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.helpers import (
    LOGIN_URL,
    LOGOUT_URL,
    ME_URL,
    PASSWORD,
    REFRESH_URL,
    SIGNUP_URL,
    auth_header,
    signup,
    unique_email,
)

pytestmark = pytest.mark.integration


def test_signup_creates_owner_and_me_works(client: TestClient) -> None:
    email = unique_email()
    tokens = signup(client, email=email, org_name="Acme Ltd")

    response = client.get(ME_URL, headers=auth_header(tokens["access_token"]))

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == email
    assert body["role"] == "owner"


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)

    response = client.post(
        SIGNUP_URL,
        json={
            "email": email,
            "password": PASSWORD,
            "full_name": "Someone Else",
            "organization_name": "Other Org",
        },
    )

    assert response.status_code == 409


def test_email_is_case_insensitive(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email.upper())

    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})

    assert response.status_code == 200


def test_login_returns_tokens_that_work(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)

    response = client.post(LOGIN_URL, json={"email": email, "password": PASSWORD})
    assert response.status_code == 200

    me = client.get(ME_URL, headers=auth_header(response.json()["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_wrong_password_and_unknown_email_look_the_same(client: TestClient) -> None:
    email = unique_email()
    signup(client, email=email)

    wrong_password = client.post(LOGIN_URL, json={"email": email, "password": "wrong-password"})
    unknown_email = client.post(LOGIN_URL, json={"email": unique_email(), "password": PASSWORD})

    assert wrong_password.status_code == 401
    assert unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()  # no hint about which part was wrong


def test_refresh_gives_new_tokens_that_work(client: TestClient) -> None:
    tokens = signup(client)

    response = client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]})

    assert response.status_code == 200
    new_tokens = response.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]
    me = client.get(ME_URL, headers=auth_header(new_tokens["access_token"]))
    assert me.status_code == 200


def test_reusing_a_refresh_token_logs_out_everywhere(client: TestClient) -> None:
    tokens = signup(client)
    rotated = client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]}).json()

    # Someone uses the OLD (already rotated) refresh token again: looks like theft
    reused = client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401

    # So even the newest refresh token must now be cancelled
    after_theft = client.post(REFRESH_URL, json={"refresh_token": rotated["refresh_token"]})
    assert after_theft.status_code == 401


def test_logout_revokes_the_refresh_token(client: TestClient) -> None:
    tokens = signup(client)

    logout = client.post(LOGOUT_URL, json={"refresh_token": tokens["refresh_token"]})
    assert logout.status_code == 204

    refresh = client.post(REFRESH_URL, json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401


def test_me_includes_the_organization_name(client: TestClient) -> None:
    tokens = signup(client, org_name="Brightpath Labs")

    me = client.get(ME_URL, headers=auth_header(tokens["access_token"])).json()

    assert me["organization_name"] == "Brightpath Labs"
