"""Semantic search: questions find the right passages, only within your own company."""

import asyncio
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import DocumentStatus
from app.services import ingestion_service
from tests.factories import make_pdf
from tests.integration.fakes import FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import ME_URL, auth_header, signup, upload

pytestmark = pytest.mark.integration

SEARCH_URL = "/api/v1/search"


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


def _ready_document(
    client: TestClient, database_url: str, store: InMemoryFileStore, token: str, pages: list[str]
) -> None:
    document = upload(client, token, data=make_pdf(pages)).json()
    status = _process(database_url, store, document["id"], _org_id(client, token))
    assert status == DocumentStatus.READY


def _search(client: TestClient, token: str, query: str, top_k: int = 5) -> Any:
    return client.post(
        SEARCH_URL, json={"query": query, "top_k": top_k}, headers=auth_header(token)
    )


def test_search_finds_the_most_relevant_passage(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    token = signup(client)["access_token"]
    _ready_document(
        client,
        database_url,
        file_store,
        token,
        [
            f"Leave policy {uuid.uuid4().hex}. Every employee gets 12 casual leaves per year.",
            "Cafeteria menu. Lunch is served from noon until two in the afternoon.",
        ],
    )

    response = _search(client, token, "How many casual leaves per year?", top_k=2)

    assert response.status_code == 200
    results = response.json()["results"]
    assert "12 casual leaves" in results[0]["content"]
    assert results[0]["page_number"] == 1
    assert results[0]["filename"].endswith(".pdf")
    assert results[0]["score"] >= results[-1]["score"]


def test_search_never_returns_another_companys_passages(
    client: TestClient, database_url: str, file_store: InMemoryFileStore
) -> None:
    acme_token = signup(client, org_name="Acme")["access_token"]
    globex_token = signup(client, org_name="Globex")["access_token"]
    _ready_document(
        client,
        database_url,
        file_store,
        acme_token,
        [f"Secret project zebracorn {uuid.uuid4().hex}. The launch date is in March."],
    )

    globex_results = _search(client, globex_token, "zebracorn launch date").json()["results"]
    acme_results = _search(client, acme_token, "zebracorn launch date").json()["results"]

    assert globex_results == []  # Globex can't find Acme's secret
    assert "zebracorn" in acme_results[0]["content"]


def test_documents_that_are_not_ready_are_not_searched(client: TestClient) -> None:
    token = signup(client)["access_token"]
    upload(client, token, data=make_pdf([f"Unprocessed policy text {uuid.uuid4().hex}."]))

    assert _search(client, token, "policy text").json()["results"] == []


def test_search_requires_login(client: TestClient) -> None:
    assert client.post(SEARCH_URL, json={"query": "anything"}).status_code == 401


def test_empty_query_is_rejected(client: TestClient) -> None:
    token = signup(client)["access_token"]
    assert _search(client, token, "   ").status_code == 422
