"""Full pipeline: upload -> worker extracts text -> chunks saved -> visible via the API."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import DocumentStatus
from app.services import ingestion_service
from tests.factories import DOCX_CONTENT_TYPE, make_docx, make_pdf
from tests.integration.fakes import FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import DOCUMENTS_URL, ME_URL, auth_header, signup, upload

pytestmark = pytest.mark.integration


def _org_id(client: TestClient, access_token: str) -> str:
    org_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["org_id"]
    return org_id


def _process(
    database_url: str, store: InMemoryFileStore, document_id: str, org_id: str
) -> DocumentStatus | None:
    async def run() -> DocumentStatus | None:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            return await ingestion_service.process_document(
                session_factory, store, FakeEmbedder(), uuid.UUID(document_id), uuid.UUID(org_id)
            )
        finally:
            await engine.dispose()

    return asyncio.run(run())


def _chunks(client: TestClient, token: str, document_id: str) -> list[dict[str, object]]:
    url = f"{DOCUMENTS_URL}/{document_id}/chunks"
    chunks: list[dict[str, object]] = client.get(url, headers=auth_header(token)).json()
    return chunks


def test_pdf_becomes_chunks_with_page_numbers(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    pdf = make_pdf(
        [
            "Leave policy. Every employee gets 12 casual leaves per year.",
            "Remote work. Staff may work from home two days a week.",
        ]
    )
    document = upload(client, token, data=pdf).json()

    status = _process(database_url, file_store, document["id"], _org_id(client, token))

    assert status == DocumentStatus.READY
    details = client.get(f"{DOCUMENTS_URL}/{document['id']}", headers=auth_header(token)).json()
    assert details["page_count"] == 2
    assert details["chunk_count"] >= 2
    chunks = _chunks(client, token, document["id"])
    assert {chunk["page_number"] for chunk in chunks} == {1, 2}
    assert any("12 casual leaves" in str(chunk["content"]) for chunk in chunks)


def test_docx_is_processed_including_tables(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    data = make_docx(
        [f"Expense policy {uuid.uuid4().hex}. Keep all receipts."],
        [["Item", "Limit"], ["Travel", "5000"]],
    )
    document = upload(
        client, token, filename="policy.docx", data=data, content_type=DOCX_CONTENT_TYPE
    ).json()

    assert _process(database_url, file_store, document["id"], _org_id(client, token)) == (
        DocumentStatus.READY
    )
    text = " ".join(str(chunk["content"]) for chunk in _chunks(client, token, document["id"]))
    assert "Keep all receipts" in text
    assert "Travel | 5000" in text


def test_pdf_without_any_text_fails_with_a_clear_message(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token, data=make_pdf([""])).json()  # like a scanned page

    status = _process(database_url, file_store, document["id"], _org_id(client, token))

    assert status == DocumentStatus.FAILED
    details = client.get(f"{DOCUMENTS_URL}/{document['id']}", headers=auth_header(token)).json()
    assert "No readable text" in details["error_message"]


def test_reprocessing_replaces_chunks_instead_of_duplicating_them(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    org_id = _org_id(client, token)
    document = upload(client, token).json()
    _process(database_url, file_store, document["id"], org_id)
    first_count = len(_chunks(client, token, document["id"]))

    client.post(f"{DOCUMENTS_URL}/{document['id']}/reprocess", headers=auth_header(token))
    _process(database_url, file_store, document["id"], org_id)

    assert len(_chunks(client, token, document["id"])) == first_count


def test_other_companies_cannot_read_chunks(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    acme_token = signup(client, org_name="Acme")["access_token"]
    globex_token = signup(client, org_name="Globex")["access_token"]
    document = upload(client, acme_token).json()
    _process(database_url, file_store, document["id"], _org_id(client, acme_token))

    url = f"{DOCUMENTS_URL}/{document['id']}/chunks"
    assert client.get(url, headers=auth_header(globex_token)).status_code == 404
