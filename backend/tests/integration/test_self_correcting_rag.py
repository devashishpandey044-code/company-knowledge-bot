"""The self-correcting loop through the real API: grading, retries and query rewriting."""

import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.graph.nodes.grade import GRADE_PROMPT
from app.graph.nodes.rewrite import REWRITE_PROMPT
from app.llm.prompting import ANSWER_PROMPT
from app.models import DocumentStatus
from app.services import ingestion_service
from tests.factories import make_pdf
from tests.integration.fakes import FakeChatLLM, FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import (
    CONVERSATIONS_URL,
    ME_URL,
    auth_header,
    parse_sse,
    signup,
    upload,
)

pytestmark = pytest.mark.integration

ASK_URL = "/api/v1/ask"


def _ready_document(
    client: TestClient, database_url: str, store: InMemoryFileStore, token: str, pages: list[str]
) -> None:
    """Upload a PDF and process it right away (no Celery worker in tests)."""
    pages = [*pages[:-1], f"{pages[-1]} Ref {uuid.uuid4().hex}."]  # unique file every time
    document = upload(client, token, data=make_pdf(pages)).json()
    org_id = client.get(ME_URL, headers=auth_header(token)).json()["org_id"]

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


def test_unhelpful_chunks_mean_i_dont_know_after_a_retry_and_no_answer_is_written(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(client, database_url, file_store, token, ["Cafeteria menu for this week."])
    monkeypatch.setattr(llm, "grade_answer", "NONE")  # the grader finds nothing helpful
    monkeypatch.setattr(llm, "calls", [])

    response = client.post(
        ASK_URL, json={"question": "Who is the CEO?"}, headers=auth_header(token)
    )

    assert response.json()["answered"] is False
    assert len(llm.calls_for(GRADE_PROMPT)) == 2  # searched twice
    assert len(llm.calls_for(REWRITE_PROMPT)) == 1  # the second search used a reworded query
    assert llm.calls_for(ANSWER_PROMPT) == []  # no answer was written from unhelpful text


def test_follow_up_question_is_rewritten_before_searching(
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
            "Casual leave. Every employee gets 12 casual leave days per year.",
            "Sick leave. Every employee gets 8 sick leave days per year.",
        ],
    )
    monkeypatch.setattr(llm, "answer", "Every employee gets 12 casual leave days [1].")
    monkeypatch.setattr(llm, "calls", [])
    conversation = client.post(CONVERSATIONS_URL, json={}, headers=auth_header(token)).json()
    url = f"{CONVERSATIONS_URL}/{conversation['id']}/messages"
    client.post(url, json={"question": "How many casual leave days?"}, headers=auth_header(token))

    monkeypatch.setattr(llm, "rewrite_answer", "How many sick leave days per year?")
    monkeypatch.setattr(llm, "answer", "Every employee gets 8 sick leave days per year [1].")
    response = client.post(
        url, json={"question": "And the other kind?"}, headers=auth_header(token)
    )

    rewrite_input = llm.calls_for(REWRITE_PROMPT)[-1][-1]["content"]
    assert "How many casual leave days?" in rewrite_input  # it saw the earlier conversation
    assert rewrite_input.endswith("Latest question: And the other kind?")
    done = parse_sse(response.text)[-1][1]
    assert done["citations"][0]["page_number"] == 2  # found the sick leave page
