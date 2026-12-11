"""Invites, roles, and proof that companies can never see each other's data."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.helpers import (
    ACCEPT_INVITE_URL,
    INVITES_URL,
    ME_URL,
    MEMBERS_URL,
    PASSWORD,
    accept_invite,
    auth_header,
    create_invite,
    signup,
    unique_email,
)

pytestmark = pytest.mark.integration


def _me(client: TestClient, access_token: str) -> dict[str, str]:
    me: dict[str, str] = client.get(ME_URL, headers=auth_header(access_token)).json()
    return me


# ---------- Invites ----------
def test_invitee_joins_the_inviters_company_with_the_invited_role(client: TestClient) -> None:
    owner = signup(client, org_name="Acme")
    email = unique_email("employee")

    invite = create_invite(client, owner["access_token"], email=email, role="member")
    employee = accept_invite(client, invite["token"])

    me = _me(client, employee["access_token"])
    assert me["email"] == email
    assert me["role"] == "member"
    assert me["org_id"] == _me(client, owner["access_token"])["org_id"]


def test_invite_can_only_be_used_once(client: TestClient) -> None:
    owner = signup(client)
    invite = create_invite(client, owner["access_token"], email=unique_email())
    accept_invite(client, invite["token"])

    second_use = client.post(
        ACCEPT_INVITE_URL,
        json={"token": invite["token"], "password": PASSWORD, "full_name": "Someone"},
    )

    assert second_use.status_code == 400


def test_fake_invite_token_is_rejected(client: TestClient) -> None:
    response = client.post(
        ACCEPT_INVITE_URL,
        json={"token": "this-is-not-a-real-token", "password": PASSWORD, "full_name": "X"},
    )
    assert response.status_code == 400


def test_nobody_can_be_invited_as_owner(client: TestClient) -> None:
    owner = signup(client)
    response = client.post(
        INVITES_URL,
        json={"email": unique_email(), "role": "owner"},
        headers=auth_header(owner["access_token"]),
    )
    assert response.status_code == 422


# ---------- Roles ----------
def test_member_cannot_invite(client: TestClient) -> None:
    owner = signup(client)
    invite = create_invite(client, owner["access_token"], email=unique_email(), role="member")
    member = accept_invite(client, invite["token"])

    response = client.post(
        INVITES_URL,
        json={"email": unique_email(), "role": "member"},
        headers=auth_header(member["access_token"]),
    )

    assert response.status_code == 403


def test_invited_admin_can_invite(client: TestClient) -> None:
    owner = signup(client)
    invite = create_invite(client, owner["access_token"], email=unique_email(), role="admin")
    admin = accept_invite(client, invite["token"])

    create_invite(client, admin["access_token"], email=unique_email())  # asserts 201 inside


def test_inviting_requires_login(client: TestClient) -> None:
    response = client.post(INVITES_URL, json={"email": unique_email(), "role": "member"})
    assert response.status_code == 401


# ---------- Tenant isolation ----------
def test_each_company_only_sees_its_own_members(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    acme_employee = unique_email("acme")
    accept_invite(client, create_invite(client, acme["access_token"], email=acme_employee)["token"])

    acme_members = client.get(MEMBERS_URL, headers=auth_header(acme["access_token"])).json()
    globex_members = client.get(MEMBERS_URL, headers=auth_header(globex["access_token"])).json()

    acme_emails = {m["email"] for m in acme_members}
    globex_emails = {m["email"] for m in globex_members}
    assert acme_employee in acme_emails
    assert acme_employee not in globex_emails
    assert acme_emails.isdisjoint(globex_emails)  # no person appears in both
    assert len(globex_members) == 1  # only Globex's owner


def test_org_id_sent_in_the_request_is_ignored(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    acme_org_id = _me(client, acme["access_token"])["org_id"]
    globex_email = _me(client, globex["access_token"])["email"]

    # Globex tries to sneak Acme's org_id into the request
    response = client.get(
        MEMBERS_URL,
        params={"org_id": acme_org_id},
        headers=auth_header(globex["access_token"]),
    )

    assert response.status_code == 200
    assert [m["email"] for m in response.json()] == [globex_email]
