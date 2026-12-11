"""Document upload, listing, deletion, and company isolation."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.integration.fakes import InMemoryFileStore
from tests.integration.helpers import (
    DOCUMENTS_URL,
    ME_URL,
    SAMPLE_PDF,
    accept_invite,
    auth_header,
    create_invite,
    signup,
    unique_email,
    upload,
)

pytestmark = pytest.mark.integration


def _org_id(client: TestClient, access_token: str) -> str:
    org_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["org_id"]
    return org_id


def test_admin_can_upload_a_pdf(client: TestClient, file_store: InMemoryFileStore) -> None:
    owner = signup(client, org_name="Acme")

    response = upload(client, owner["access_token"], filename="Employee Handbook.pdf")

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["filename"] == "Employee_Handbook.pdf"
    assert body["status"] == "queued"
    org_id = _org_id(client, owner["access_token"])
    assert any(key.startswith(f"org_{org_id}/{body['id']}/") for key in file_store.files)


def test_member_cannot_upload(client: TestClient) -> None:
    owner = signup(client)
    invite = create_invite(client, owner["access_token"], email=unique_email(), role="member")
    member = accept_invite(client, invite["token"])

    assert upload(client, member["access_token"]).status_code == 403


def test_the_same_file_cannot_be_uploaded_twice(client: TestClient) -> None:
    owner = signup(client)
    data = SAMPLE_PDF + b"identical content"

    assert upload(client, owner["access_token"], data=data).status_code == 201
    duplicate = upload(client, owner["access_token"], data=data, filename="copy.pdf")

    assert duplicate.status_code == 409


def test_unsupported_file_type_is_rejected(client: TestClient) -> None:
    owner = signup(client)
    response = upload(
        client,
        owner["access_token"],
        filename="setup.exe",
        data=b"MZ executable",
        content_type="application/octet-stream",
    )
    assert response.status_code == 415


def test_file_pretending_to_be_a_pdf_is_rejected(client: TestClient) -> None:
    owner = signup(client)
    response = upload(client, owner["access_token"], filename="fake.pdf", data=b"not a pdf")
    assert response.status_code == 415


def test_too_large_file_is_rejected(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    owner = signup(client)
    big_pdf = SAMPLE_PDF + b"0" * (1024 * 1024 + 10)

    assert upload(client, owner["access_token"], data=big_pdf).status_code == 413


def test_companies_only_see_their_own_documents(client: TestClient) -> None:
    acme = signup(client, org_name="Acme")
    globex = signup(client, org_name="Globex")
    document = upload(client, acme["access_token"]).json()
    acme_headers = auth_header(acme["access_token"])
    globex_headers = auth_header(globex["access_token"])

    assert client.get(DOCUMENTS_URL, headers=globex_headers).json() == []
    assert (
        client.get(f"{DOCUMENTS_URL}/{document['id']}", headers=globex_headers).status_code == 404
    )
    assert (
        client.delete(f"{DOCUMENTS_URL}/{document['id']}", headers=globex_headers).status_code
        == 404
    )
    acme_ids = [d["id"] for d in client.get(DOCUMENTS_URL, headers=acme_headers).json()]
    assert acme_ids == [document["id"]]


def test_admin_can_delete_a_document(client: TestClient, file_store: InMemoryFileStore) -> None:
    owner = signup(client)
    headers = auth_header(owner["access_token"])
    document = upload(client, owner["access_token"]).json()
    files_before = len(file_store.files)

    assert client.delete(f"{DOCUMENTS_URL}/{document['id']}", headers=headers).status_code == 204
    assert client.get(f"{DOCUMENTS_URL}/{document['id']}", headers=headers).status_code == 404
    assert len(file_store.files) == files_before - 1  # the stored file is gone too
