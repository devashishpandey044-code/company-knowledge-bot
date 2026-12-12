"""Startup must create every shared service the endpoints depend on.

Integration tests replace these services with fakes, so without this test a missing one
(for example the LLM) would only show up as a 503 in the real app.
"""

from fastapi.testclient import TestClient

from app.main import create_app


def test_startup_creates_every_shared_service() -> None:
    # A fresh app, so this test never touches the app the integration tests are using
    app = create_app()
    with TestClient(app):  # "with" runs the startup code (no network calls happen yet)
        for name in ("redis", "file_store", "document_queue", "embedder", "llm"):
            assert getattr(app.state, name, None) is not None, f"app.state.{name} is missing"
