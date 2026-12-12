"""Ask: answers come only from your own company's documents, with citations."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.llm.citations import I_DONT_KNOW
from app.models import DocumentStatus
from app.services import ingestion_service
from tests.factories import make_pdf
from tests.integration.fakes import FakeChatLLM, FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import ME_URL, auth_header, signup, upload

pytestmark = pytest.mark.integration

ASK_URL = "/api/v1/ask"


def _org_id(client: TestClient, access_token: str) -> str:
    org_id: str = client.get(ME_URL, headers=auth_header(access_token)).json()["org_id"]
    return org_id


def _ready_document(
    client: TestClient, database_url: str, store: InMemoryFileStore, token: str, pages: list[str]
) -> None:
    document = upload(client, token, data=make_pdf(pages)).json()
    org_id = _org_id(client, token)

    async def run() -> DocumentStatus | None:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            session_factory = async_sessionmaker(engine, expire_on_commit=False)
            return await ingestion_service.process_document(
                session_factory, store, FakeEmbedder(), uuid.UUID(document["id"]), uuid.UUID(org_id)
            )
        finally:
            await engine.dispose()

    assert asyncio.run(run()) == DocumentStatus.READY


def _ask(client: TestClient, token: str, question: str) -> dict[str, object]:
    response = client.post(ASK_URL, json={"question": question}, headers=auth_header(token))
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def test_answer_comes_with_a_citation_to_the_right_page(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(
        client,
        database_url,
        file_store,
        token,
        [
            "Cafeteria menu. Lunch is served from noon until two in the afternoon.",
            f"Leave policy {uuid.uuid4().hex}. Every employee gets 12 casual leaves per year.",
        ],
    )
    monkeypatch.setattr(llm, "answer", "Every employee gets 12 casual leaves per year [1].")

    body = _ask(client, token, "How many casual leaves per year?")

    assert body["answered"] is True
    assert body["prompt_version"] == "answer_v1"
    citations = body["citations"]
    assert isinstance(citations, list) and len(citations) == 1
    assert citations[0]["page_number"] == 2  # source [1] = best match = the leave page
    assert "casual leaves" in citations[0]["snippet"]


def test_question_and_sources_are_sent_to_the_llm(
    client: TestClient, database_url: str, file_store: InMemoryFileStore, llm: FakeChatLLM
) -> None:
    token = signup(client)["access_token"]
    secret = f"zebracorn-{uuid.uuid4().hex}"
    _ready_document(
        client, database_url, file_store, token, [f"Project {secret} launches in March."]
    )

    _ask(client, token, "When does the project launch?")

    system, user = llm.calls[-1][0]["content"], llm.calls[-1][1]["content"]
    assert "ONLY" in system
    assert secret in user
    assert '<source id="1"' in user
    assert user.endswith("Question: When does the project launch?")


def test_no_matching_documents_means_i_dont_know_without_calling_the_llm(
    client: TestClient, llm: FakeChatLLM
) -> None:
    token = signup(client)["access_token"]  # a brand-new company with no documents
    calls_before = len(llm.calls)

    body = _ask(client, token, "What is the leave policy?")

    assert body["answered"] is False
    assert body["answer"] == I_DONT_KNOW
    assert len(llm.calls) == calls_before  # no LLM call at all


def test_another_companys_documents_never_reach_the_llm(
    client: TestClient, database_url: str, file_store: InMemoryFileStore, llm: FakeChatLLM
) -> None:
    acme_token = signup(client, org_name="Acme")["access_token"]
    globex_token = signup(client, org_name="Globex")["access_token"]
    secret = f"zebracorn-{uuid.uuid4().hex}"
    _ready_document(
        client, database_url, file_store, acme_token, [f"Secret project {secret} launches soon."]
    )
    calls_before = len(llm.calls)

    body = _ask(client, globex_token, f"When does project {secret} launch?")

    assert body["answered"] is False
    assert len(llm.calls) == calls_before  # Acme's text was never sent anywhere for Globex


def test_llm_saying_it_doesnt_know_is_reported_as_unanswered(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(
        client, database_url, file_store, token, [f"Parking rules {uuid.uuid4().hex} apply."]
    )
    monkeypatch.setattr(llm, "answer", I_DONT_KNOW)

    body = _ask(client, token, "What is the parking fee?")

    assert body["answered"] is False
    assert body["citations"] == []


def test_llm_outage_returns_503(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(
        client, database_url, file_store, token, [f"Travel policy {uuid.uuid4().hex} details."]
    )
    monkeypatch.setattr(llm, "fail", True)

    response = client.post(
        ASK_URL, json={"question": "What is the travel policy?"}, headers=auth_header(token)
    )

    assert response.status_code == 503


def test_ask_requires_login(client: TestClient) -> None:
    assert client.post(ASK_URL, json={"question": "Anything?"}).status_code == 401
