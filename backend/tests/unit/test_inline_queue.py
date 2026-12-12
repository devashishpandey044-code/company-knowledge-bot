"""The inline queue: background processing inside the API process."""

import asyncio
import uuid
from typing import Any

import pytest

from app.services import ingestion_service
from app.workers.queue import InlineDocumentQueue


class Recorder:
    def __init__(self, outcomes: list[Exception | None]) -> None:
        self.outcomes = outcomes
        self.calls = 0
        self.failed: list[str] = []
        self.running = 0
        self.max_running = 0

    async def process(self, *args: Any) -> None:
        self.calls += 1
        self.running += 1
        self.max_running = max(self.max_running, self.running)
        await asyncio.sleep(0.01)
        self.running -= 1
        outcome = self.outcomes.pop(0) if self.outcomes else None
        if outcome is not None:
            raise outcome

    async def mark_failed(self, _factory: Any, _doc: Any, _org: Any, message: str) -> None:
        self.failed.append(message)


def _queue(monkeypatch: pytest.MonkeyPatch, recorder: Recorder) -> InlineDocumentQueue:
    monkeypatch.setattr(ingestion_service, "process_document", recorder.process)
    monkeypatch.setattr(ingestion_service, "mark_failed", recorder.mark_failed)
    return InlineDocumentQueue(object(), object(), object(), retry_delay_seconds=0)  # type: ignore[arg-type]


def test_temporary_errors_are_retried_until_it_works(monkeypatch: pytest.MonkeyPatch) -> None:
    transient = ingestion_service.TransientProcessingError("storage down")
    recorder = Recorder([transient, transient, None])

    async def run() -> None:
        queue = _queue(monkeypatch, recorder)
        await queue.enqueue(uuid.uuid4(), uuid.uuid4())
        await queue.wait_until_idle()

    asyncio.run(run())
    assert recorder.calls == 3
    assert recorder.failed == []


def test_unexpected_errors_mark_the_document_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder([ValueError("bug")])

    async def run() -> None:
        queue = _queue(monkeypatch, recorder)
        await queue.enqueue(uuid.uuid4(), uuid.uuid4())
        await queue.wait_until_idle()

    asyncio.run(run())
    assert recorder.calls == 1
    assert recorder.failed == ["Unexpected error while processing. Try again."]


def test_documents_are_processed_one_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = Recorder([])

    async def run() -> None:
        queue = _queue(monkeypatch, recorder)
        for _ in range(3):
            await queue.enqueue(uuid.uuid4(), uuid.uuid4())
        await queue.wait_until_idle()

    asyncio.run(run())
    assert recorder.calls == 3
    assert recorder.max_running == 1  # the CPU-heavy model never runs twice at once
