"""Background processing: upload -> queued -> processing -> ready / failed."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import DocumentStatus
from app.services import ingestion_service
from tests.integration.fakes import FakeDocumentQueue, FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import DOCUMENTS_URL, ME_URL, auth_header, signup, upload

pytestmark = pytest.mark.integration


def _org_id(client: TestClient, access_token: str) -> str:
    org_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["org_id"]
    return org_id


def _document(client: TestClient, access_token: str, document_id: str) -> dict[str, str]:
    url = f"{DOCUMENTS_URL}/{document_id}"
    body: dict[str, str] = client.get(url, headers=auth_header(access_token)).json()
    return body


def _storage_key(store: InMemoryFileStore, document_id: str) -> str:
    return next(key for key in store.files if f"/{document_id}/" in key)


def _process(
    database_url: str, store: InMemoryFileStore, document_id: str, org_id: str
) -> DocumentStatus | None:
    """Run the worker's pipeline directly, the same way the Celery task does."""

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


def test_upload_hands_the_document_to_the_worker(
    client: TestClient, document_queue: FakeDocumentQueue
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token).json()

    assert (document["id"], _org_id(client, token)) in document_queue.jobs


def test_processing_moves_a_document_to_ready(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token).json()

    status = _process(database_url, file_store, document["id"], _org_id(client, token))

    assert status == DocumentStatus.READY
    assert _document(client, token, document["id"])["status"] == "ready"


def test_processing_the_same_document_twice_is_safe(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token).json()
    org_id = _org_id(client, token)

    assert _process(database_url, file_store, document["id"], org_id) == DocumentStatus.READY
    assert _process(database_url, file_store, document["id"], org_id) == DocumentStatus.READY


def test_corrupted_file_marks_the_document_failed(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token).json()
    file_store.files[_storage_key(file_store, document["id"])] = b"%PDF- tampered content"

    status = _process(database_url, file_store, document["id"], _org_id(client, token))

    assert status == DocumentStatus.FAILED
    body = _document(client, token, document["id"])
    assert body["status"] == "failed"
    assert body["error_message"]


def test_missing_file_is_a_temporary_error_that_gets_retried(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    document = upload(client, token).json()
    del file_store.files[_storage_key(file_store, document["id"])]

    with pytest.raises(ingestion_service.TransientProcessingError):
        _process(database_url, file_store, document["id"], _org_id(client, token))

    assert _document(client, token, document["id"])["status"] == "processing"


def test_admin_can_reprocess_a_failed_document(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    document_queue: FakeDocumentQueue,
) -> None:
    token = signup(client)["access_token"]
    org_id = _org_id(client, token)
    document = upload(client, token).json()
    file_store.files[_storage_key(file_store, document["id"])] = b"%PDF- tampered content"
    _process(database_url, file_store, document["id"], org_id)

    response = client.post(
        f"{DOCUMENTS_URL}/{document['id']}/reprocess", headers=auth_header(token)
    )

    assert response.status_code == 200
    assert response.json()["status"] == "queued"
    assert document_queue.jobs.count((document["id"], org_id)) == 2  # upload + reprocess
