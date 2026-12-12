"""Startup must create every shared service the endpoints depend on.

Integration tests replace these services with fakes, so without this test a missing one
(for example the LLM) would only show up as a 503 in the real app.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.workers.queue import CeleryDocumentQueue, InlineDocumentQueue


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch):  # type: ignore[no-untyped-def]
    """Change settings for one test, then put everything back."""
    get_settings.cache_clear()
    yield monkeypatch
    monkeypatch.undo()
    get_settings.cache_clear()


def test_startup_creates_every_shared_service() -> None:
    # A fresh app, so this test never touches the app the integration tests are using
    app = create_app()
    with TestClient(app):  # "with" runs the startup code (no network calls happen yet)
        for name in ("redis", "file_store", "document_queue", "embedder", "llm"):
            assert getattr(app.state, name, None) is not None, f"app.state.{name} is missing"
        assert isinstance(app.state.document_queue, CeleryDocumentQueue)


def test_inline_mode_processes_documents_in_the_api(env: pytest.MonkeyPatch) -> None:
    env.setenv("DOCUMENT_QUEUE", "inline")
    app = create_app()
    with TestClient(app):
        assert isinstance(app.state.document_queue, InlineDocumentQueue)


def test_unsafe_production_settings_stop_the_app(env: pytest.MonkeyPatch) -> None:
    env.setenv("ENVIRONMENT", "production")
    env.setenv("JWT_SECRET", "change-me")
    app = create_app()
    with pytest.raises(RuntimeError, match="JWT_SECRET"), TestClient(app):
        pass
