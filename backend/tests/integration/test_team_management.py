"""Managing a team: pending invites, revoking invites, changing roles, removing people."""

import pytest
from fastapi.testclient import TestClient

from tests.integration.helpers import (
    INVITES_URL,
    ME_URL,
    MEMBERS_URL,
    PASSWORD,
    REFRESH_URL,
    accept_invite,
    auth_header,
    create_invite,
    signup,
    unique_email,
)

pytestmark = pytest.mark.integration

PREVIEW_URL = f"{INVITES_URL}/preview"


def _user_id(client: TestClient, access_token: str) -> str:
    user_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["user_id"]
    return user_id


def _join(client: TestClient, owner_token: str, role: str = "member") -> dict[str, str]:
    invite = create_invite(client, owner_token, email=unique_email(role), role=role)
    return accept_invite(client, invite["token"])


# ---------- Pending invites ----------
def test_admin_sees_pending_invites_but_not_accepted_ones(client: TestClient) -> None:
    owner = signup(client)
    waiting = create_invite(client, owner["access_token"], email=unique_email("waiting"))
    accepted = create_invite(client, owner["access_token"], email=unique_email("joined"))
    accept_invite(client, accepted["token"])

    response = client.get(INVITES_URL, headers=auth_header(owner["access_token"]))

    assert response.status_code == 200
    invites = response.json()
    assert [invite["email"] for invite in invites] == [waiting["email"]]
    assert "token" not in invites[0]  # the secret link is never shown again


def test_members_cannot_see_pending_invites(client: TestClient) -> None:
    owner = signup(client)
    member = _join(client, owner["access_token"])

    response = client.get(INVITES_URL, headers=auth_header(member["access_token"]))

    assert response.status_code == 403


def test_pending_invites_of_another_company_are_invisible(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    create_invite(client, acme["access_token"], email=unique_email("acme-hire"))

    response = client.get(INVITES_URL, headers=auth_header(globex["access_token"]))

    assert response.json() == []


# ---------- Revoking ----------
def test_revoked_invite_link_stops_working(client: TestClient) -> None:
    owner = signup(client)
    invite = create_invite(client, owner["access_token"], email=unique_email())

    revoked = client.delete(
        f"{INVITES_URL}/{invite['invite_id']}", headers=auth_header(owner["access_token"])
    )
    assert revoked.status_code == 204

    preview = client.post(PREVIEW_URL, json={"token": invite["token"]})
    assert preview.status_code == 400
    accept = client.post(
        f"{INVITES_URL}/accept",
        json={"token": invite["token"], "password": PASSWORD, "full_name": "Late"},
    )
    assert accept.status_code == 400


def test_cannot_revoke_another_companys_invite(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    invite = create_invite(client, acme["access_token"], email=unique_email())

    response = client.delete(
        f"{INVITES_URL}/{invite['invite_id']}", headers=auth_header(globex["access_token"])
    )

    assert response.status_code == 404
    still_works = client.post(PREVIEW_URL, json={"token": invite["token"]})
    assert still_works.status_code == 200


# ---------- Preview ----------
def test_invite_preview_shows_company_email_and_role(client: TestClient) -> None:
    owner = signup(client, org_name="Northwind Traders")
    email = unique_email("new-admin")
    invite = create_invite(client, owner["access_token"], email=email, role="admin")

    response = client.post(PREVIEW_URL, json={"token": invite["token"]})

    assert response.status_code == 200
    body = response.json()
    assert body["organization_name"] == "Northwind Traders"
    assert body["email"] == email
    assert body["role"] == "admin"


# ---------- Changing roles ----------
def test_owner_can_promote_a_member_to_admin(client: TestClient) -> None:
    owner = signup(client)
    member = _join(client, owner["access_token"])
    member_id = _user_id(client, member["access_token"])

    response = client.patch(
        f"{MEMBERS_URL}/{member_id}",
        json={"role": "admin"},
        headers=auth_header(owner["access_token"]),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    # The new role applies at once: the promoted person can now invite others
    can_invite = client.get(INVITES_URL, headers=auth_header(member["access_token"]))
    assert can_invite.status_code == 200


def test_nobody_can_be_made_owner(client: TestClient) -> None:
    owner = signup(client)
    member = _join(client, owner["access_token"])

    response = client.patch(
        f"{MEMBERS_URL}/{_user_id(client, member['access_token'])}",
        json={"role": "owner"},
        headers=auth_header(owner["access_token"]),
    )

    assert response.status_code == 422


def test_admin_cannot_change_the_owner(client: TestClient) -> None:
    owner = signup(client)
    admin = _join(client, owner["access_token"], role="admin")

    response = client.patch(
        f"{MEMBERS_URL}/{_user_id(client, owner['access_token'])}",
        json={"role": "member"},
        headers=auth_header(admin["access_token"]),
    )

    assert response.status_code == 403


def test_you_cannot_change_your_own_role(client: TestClient) -> None:
    owner = signup(client)
    admin = _join(client, owner["access_token"], role="admin")

    response = client.patch(
        f"{MEMBERS_URL}/{_user_id(client, admin['access_token'])}",
        json={"role": "member"},
        headers=auth_header(admin["access_token"]),
    )

    assert response.status_code == 403


def test_members_cannot_change_roles(client: TestClient) -> None:
    owner = signup(client)
    member = _join(client, owner["access_token"])
    other = _join(client, owner["access_token"])

    response = client.patch(
        f"{MEMBERS_URL}/{_user_id(client, other['access_token'])}",
        json={"role": "admin"},
        headers=auth_header(member["access_token"]),
    )

    assert response.status_code == 403


def test_cannot_change_someone_in_another_company(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    acme_member = _join(client, acme["access_token"])

    response = client.patch(
        f"{MEMBERS_URL}/{_user_id(client, acme_member['access_token'])}",
        json={"role": "admin"},
        headers=auth_header(globex["access_token"]),
    )

    assert response.status_code == 404


# ---------- Removing ----------
def test_removed_member_loses_access_and_is_signed_out(client: TestClient) -> None:
    owner = signup(client)
    member = _join(client, owner["access_token"])
    member_id = _user_id(client, member["access_token"])

    response = client.delete(
        f"{MEMBERS_URL}/{member_id}", headers=auth_header(owner["access_token"])
    )
    assert response.status_code == 204

    members = client.get(MEMBERS_URL, headers=auth_header(owner["access_token"])).json()
    assert member_id not in [m["user_id"] for m in members]
    # Their current access token is refused (no membership any more)...
    assert client.get(ME_URL, headers=auth_header(member["access_token"])).status_code == 401
    # ...and they can't get a new one with their refresh token
    client.cookies.clear()
    refresh = client.post(REFRESH_URL, json={"refresh_token": member["refresh_token"]})
    assert refresh.status_code == 401


def test_owner_cannot_be_removed(client: TestClient) -> None:
    owner = signup(client)
    admin = _join(client, owner["access_token"], role="admin")

    response = client.delete(
        f"{MEMBERS_URL}/{_user_id(client, owner['access_token'])}",
        headers=auth_header(admin["access_token"]),
    )

    assert response.status_code == 403


def test_you_cannot_remove_yourself(client: TestClient) -> None:
    owner = signup(client)
    admin = _join(client, owner["access_token"], role="admin")

    response = client.delete(
        f"{MEMBERS_URL}/{_user_id(client, admin['access_token'])}",
        headers=auth_header(admin["access_token"]),
    )

    assert response.status_code == 403


def test_members_list_includes_when_each_person_joined(client: TestClient) -> None:
    owner = signup(client)
    _join(client, owner["access_token"])

    members = client.get(MEMBERS_URL, headers=auth_header(owner["access_token"])).json()

    assert len(members) == 2
    assert all(member["joined_at"] for member in members)
