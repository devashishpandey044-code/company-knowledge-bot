"""AI limits: per-person speed limit and per-company daily quota, both answered with 429."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from tests.integration.helpers import (
    CONVERSATIONS_URL,
    accept_invite,
    auth_header,
    create_invite,
    signup,
    unique_email,
)

pytestmark = pytest.mark.integration

ASK_URL = "/api/v1/ask"
USAGE_URL = "/api/v1/usage"


def _ask(client: TestClient, token: str) -> int:
    # A company with no documents gets "I don't know" without any LLM call: fast and free
    response = client.post(ASK_URL, json={"question": "Anything?"}, headers=auth_header(token))
    return response.status_code


def _company_of_two(client: TestClient) -> tuple[str, str]:
    owner = signup(client)["access_token"]
    invite = create_invite(client, owner, email=unique_email("colleague"))
    colleague = accept_invite(client, invite["token"])["access_token"]
    return owner, colleague


def test_one_person_asking_too_fast_is_slowed_down(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_questions_per_user_per_minute", 2)
    owner, colleague = _company_of_two(client)

    assert [_ask(client, owner) for _ in range(3)] == [200, 200, 429]

    blocked = client.post(ASK_URL, json={"question": "Again?"}, headers=auth_header(owner))
    assert 0 < int(blocked.headers["Retry-After"]) <= 60
    assert _ask(client, colleague) == 200  # the limit is per person, not per company


def test_company_daily_quota_is_shared_by_its_members(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_questions_per_org_per_day", 2)
    owner, colleague = _company_of_two(client)
    other_company = signup(client)["access_token"]

    assert _ask(client, owner) == 200
    assert _ask(client, colleague) == 200
    blocked = client.post(ASK_URL, json={"question": "One more?"}, headers=auth_header(owner))

    assert blocked.status_code == 429
    assert "today's AI question limit" in blocked.json()["detail"]
    assert 0 < int(blocked.headers["Retry-After"]) <= 86400
    assert _ask(client, other_company) == 200  # other companies are not affected


def test_usage_shows_todays_questions_and_ignores_refused_ones(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_questions_per_org_per_day", 2)
    token = signup(client)["access_token"]
    statuses = [_ask(client, token) for _ in range(3)]

    usage = client.get(USAGE_URL, headers=auth_header(token)).json()

    assert statuses == [200, 200, 429]
    assert usage["questions_used"] == 2  # the refused third question isn't counted
    assert usage["daily_limit"] == 2
    assert usage["remaining"] == 0
    assert 0 < usage["resets_in_seconds"] <= 86400


def test_chat_messages_count_towards_the_limits(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_questions_per_user_per_minute", 1)
    token = signup(client)["access_token"]
    conversation = client.post(CONVERSATIONS_URL, json={}, headers=auth_header(token)).json()
    url = f"{CONVERSATIONS_URL}/{conversation['id']}/messages"

    first = client.post(url, json={"question": "Hello?"}, headers=auth_header(token))
    second = client.post(url, json={"question": "Hello again?"}, headers=auth_header(token))

    assert first.status_code == 200
    assert second.status_code == 429


def test_usage_requires_login(client: TestClient) -> None:
    assert client.get(USAGE_URL).status_code == 401
