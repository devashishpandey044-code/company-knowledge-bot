"""The inline queue (used on the small production server) against a real database."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.workers.queue import InlineDocumentQueue
from tests.integration.fakes import FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import DOCUMENTS_URL, ME_URL, auth_header, signup, upload

pytestmark = pytest.mark.integration


def _run_queue(database_url: str, store: InMemoryFileStore, document_id: str, org_id: str) -> None:
    async def run() -> None:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            queue = InlineDocumentQueue(
                async_sessionmaker(engine, expire_on_commit=False),
                store,
                FakeEmbedder(),
                retry_delay_seconds=0,  # don't wait between retries in tests
            )
            assert await queue.enqueue(uuid.UUID(document_id), uuid.UUID(org_id))
            await queue.wait_until_idle()
        finally:
            await engine.dispose()

    asyncio.run(run())


def _status(client: TestClient, token: str, document_id: str) -> dict[str, str]:
    body: dict[str, str] = client.get(
        f"{DOCUMENTS_URL}/{document_id}", headers=auth_header(token)
    ).json()
    return body


def test_inline_queue_processes_an_upload_to_ready(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    org_id = client.get(ME_URL, headers=auth_header(token)).json()["org_id"]
    document = upload(client, token).json()

    _run_queue(database_url, file_store, document["id"], org_id)

    assert _status(client, token, document["id"])["status"] == "ready"


def test_inline_queue_gives_up_after_retries_and_explains_why(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    org_id = client.get(ME_URL, headers=auth_header(token)).json()["org_id"]
    document = upload(client, token).json()
    key = next(k for k in file_store.files if f"/{document['id']}/" in k)
    del file_store.files[key]  # storage "unavailable": a temporary error every time

    _run_queue(database_url, file_store, document["id"], org_id)

    body = _status(client, token, document["id"])
    assert body["status"] == "failed"
    assert body["error_message"] == "A temporary problem kept happening. Try again."
