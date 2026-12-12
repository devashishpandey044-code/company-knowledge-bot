"""Chat: private conversations, streamed answers, history and follow-up questions."""

import asyncio
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.llm.citations import I_DONT_KNOW
from app.models import DocumentStatus
from app.services import ingestion_service
from tests.factories import make_pdf
from tests.integration.fakes import FakeChatLLM, FakeEmbedder, InMemoryFileStore
from tests.integration.helpers import (
    CONVERSATIONS_URL,
    ME_URL,
    accept_invite,
    auth_header,
    create_invite,
    parse_sse,
    signup,
    unique_email,
    upload,
)

pytestmark = pytest.mark.integration

LEAVE_PAGES = [
    "Cafeteria menu. Lunch is served from noon until two in the afternoon.",
    "Leave policy. Every employee gets 12 casual leaves per year and 8 sick leaves per year.",
]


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


def _new_chat(client: TestClient, token: str, title: str | None = None) -> str:
    body = {"title": title} if title else {}
    response = client.post(CONVERSATIONS_URL, json=body, headers=auth_header(token))
    assert response.status_code == 201, response.text
    conversation_id: str = response.json()["id"]
    return conversation_id


def _send(
    client: TestClient, token: str, conversation_id: str, question: str
) -> list[tuple[str, dict[str, Any]]]:
    response = client.post(
        f"{CONVERSATIONS_URL}/{conversation_id}/messages",
        json={"question": question},
        headers=auth_header(token),
    )
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("text/event-stream")
    return parse_sse(response.text)


def _detail(client: TestClient, token: str, conversation_id: str) -> dict[str, Any]:
    response = client.get(f"{CONVERSATIONS_URL}/{conversation_id}", headers=auth_header(token))
    assert response.status_code == 200, response.text
    detail: dict[str, Any] = response.json()
    return detail


def test_new_chat_is_empty_and_appears_in_my_list(client: TestClient) -> None:
    token = signup(client)["access_token"]

    conversation_id = _new_chat(client, token, title="Leave questions")

    listed = client.get(CONVERSATIONS_URL, headers=auth_header(token)).json()
    assert [c["id"] for c in listed] == [conversation_id]
    detail = _detail(client, token, conversation_id)
    assert detail["title"] == "Leave questions"
    assert detail["messages"] == []


def test_answer_streams_in_pieces_and_is_saved_with_citations(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(client, database_url, file_store, token, LEAVE_PAGES)
    monkeypatch.setattr(llm, "answer", "Every employee gets 12 casual leaves per year [1].")
    conversation_id = _new_chat(client, token)

    events = _send(client, token, conversation_id, "How many casual leaves per year?")

    tokens = [data["text"] for name, data in events if name == "token"]
    assert len(tokens) > 1  # it really arrived in pieces
    assert "".join(tokens) == "Every employee gets 12 casual leaves per year [1]."
    name, done = events[-1]
    assert name == "done"
    assert done["answered"] is True
    assert done["citations"][0]["page_number"] == 2

    detail = _detail(client, token, conversation_id)
    assert detail["title"] == "How many casual leaves per year?"  # named after 1st question
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    answer = detail["messages"][1]
    assert answer["id"] == done["message_id"]
    assert answer["content"] == "Every employee gets 12 casual leaves per year [1]."
    assert answer["citations"][0]["page_number"] == 2


def test_follow_up_question_is_sent_with_the_earlier_conversation(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(client, database_url, file_store, token, LEAVE_PAGES)
    monkeypatch.setattr(llm, "answer", "Every employee gets 12 casual leaves per year [1].")
    conversation_id = _new_chat(client, token)
    _send(client, token, conversation_id, "How many casual leaves per year?")

    _send(client, token, conversation_id, "What about sick leave?")

    prompt = llm.calls[-1]
    assert [m["role"] for m in prompt] == ["system", "user", "assistant", "user"]
    assert prompt[1]["content"] == "How many casual leaves per year?"
    assert prompt[2]["content"] == "Every employee gets 12 casual leaves per year."  # no [1]
    assert prompt[3]["content"].endswith("Question: What about sick leave?")
    assert len(_detail(client, token, conversation_id)["messages"]) == 4


def test_no_documents_means_i_dont_know_without_calling_the_llm(
    client: TestClient, llm: FakeChatLLM
) -> None:
    token = signup(client)["access_token"]  # a brand-new company with no documents
    conversation_id = _new_chat(client, token)
    calls_before = len(llm.calls)

    events = _send(client, token, conversation_id, "What is the leave policy?")

    assert events[0] == ("token", {"text": I_DONT_KNOW})
    assert events[-1][1]["answered"] is False
    assert len(llm.calls) == calls_before
    assert _detail(client, token, conversation_id)["messages"][1]["answered"] is False


def test_llm_outage_sends_an_error_event_and_saves_nothing(
    client: TestClient,
    database_url: str,
    file_store: InMemoryFileStore,
    llm: FakeChatLLM,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = signup(client)["access_token"]
    _ready_document(client, database_url, file_store, token, LEAVE_PAGES)
    monkeypatch.setattr(llm, "fail", True)
    conversation_id = _new_chat(client, token)

    events = _send(client, token, conversation_id, "How many casual leaves per year?")

    assert [name for name, _ in events] == ["error"]
    assert _detail(client, token, conversation_id)["messages"] == []


def test_chats_are_private_even_inside_the_same_company(client: TestClient) -> None:
    owner = signup(client, org_name="Acme")["access_token"]
    invite = create_invite(client, owner, email=unique_email("colleague"))
    colleague = accept_invite(client, invite["token"])["access_token"]
    outsider = signup(client, org_name="Globex")["access_token"]
    conversation_id = _new_chat(client, owner, title="My private chat")
    url = f"{CONVERSATIONS_URL}/{conversation_id}"

    for token in (colleague, outsider):
        headers = auth_header(token)
        assert client.get(url, headers=headers).status_code == 404
        assert client.get(CONVERSATIONS_URL, headers=headers).json() == []
        question = {"question": "Hello?"}
        assert client.post(f"{url}/messages", json=question, headers=headers).status_code == 404
        assert client.delete(url, headers=headers).status_code == 404

    assert _detail(client, owner, conversation_id)["title"] == "My private chat"


def test_deleting_a_chat_removes_it(client: TestClient) -> None:
    token = signup(client)["access_token"]
    conversation_id = _new_chat(client, token)

    response = client.delete(f"{CONVERSATIONS_URL}/{conversation_id}", headers=auth_header(token))

    assert response.status_code == 204
    url = f"{CONVERSATIONS_URL}/{conversation_id}"
    assert client.get(url, headers=auth_header(token)).status_code == 404


def test_chat_requires_login(client: TestClient) -> None:
    assert client.get(CONVERSATIONS_URL).status_code == 401
    assert client.post(CONVERSATIONS_URL, json={}).status_code == 401


def test_chat_tables_have_row_level_security(database_url: str) -> None:
    async def run() -> dict[str, bool]:
        engine = create_async_engine(database_url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(
                    text(
                        "SELECT relname, relrowsecurity FROM pg_class "
                        "WHERE relname IN ('conversations', 'messages')"
                    )
                )
                return {name: enabled for name, enabled in result.all()}
        finally:
            await engine.dispose()

    assert asyncio.run(run()) == {"conversations": True, "messages": True}
