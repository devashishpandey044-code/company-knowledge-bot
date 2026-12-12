"""Hands documents to the background worker. Tests swap in a fake queue."""

import asyncio
import logging
import uuid
from typing import Annotated, Protocol

from fastapi import Depends, HTTPException, Request, status
from kombu.exceptions import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.retrieval.embedder import Embedder
from app.services import ingestion_service
from app.storage.file_store import FileStore
from app.workers.tasks import MAX_RETRIES, process_document

logger = logging.getLogger(__name__)


class DocumentQueue(Protocol):
    """Anything that can schedule a document for processing."""

    async def enqueue(self, document_id: uuid.UUID, org_id: uuid.UUID) -> bool: ...


class CeleryDocumentQueue:
    """Sends the job to Celery through Redis."""

    def _send(self, document_id: uuid.UUID, org_id: uuid.UUID) -> None:
        # retry=False: fail fast if Redis is down instead of making the request hang
        process_document.apply_async(args=[str(document_id), str(org_id)], retry=False)

    async def enqueue(self, document_id: uuid.UUID, org_id: uuid.UUID) -> bool:
        try:
            await asyncio.to_thread(self._send, document_id, org_id)
        except (OperationalError, OSError):
            # The upload is still saved as "queued"; an admin can press "reprocess" later
            logger.warning("Job queue unavailable; document %s stays queued", document_id)
            return False
        return True


class InlineDocumentQueue:
    """Processes documents inside the API process, one at a time.

    For a single small server: it reuses the API's embedding model instead of loading a
    second copy in a worker process (the model and AI libraries need ~700 MB of memory).
    Trade-off: a job that is running when the API restarts is not resumed. The document
    then stays "processing", and an admin can press "Reprocess".
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        store: FileStore,
        embedder: Embedder,
        *,
        max_retries: int = MAX_RETRIES,
        retry_delay_seconds: float = 10,
    ) -> None:
        self._session_factory = session_factory
        self._store = store
        self._embedder = embedder
        self._max_retries = max_retries
        self._retry_delay = retry_delay_seconds
        self._one_at_a_time = asyncio.Semaphore(1)  # embedding uses the whole CPU
        self._tasks: set[asyncio.Task[None]] = set()

    async def enqueue(self, document_id: uuid.UUID, org_id: uuid.UUID) -> bool:
        task = asyncio.create_task(self._process(document_id, org_id))
        self._tasks.add(task)  # keep a reference, or Python may garbage-collect the task
        task.add_done_callback(self._tasks.discard)
        return True

    async def _process(self, document_id: uuid.UUID, org_id: uuid.UUID) -> None:
        async with self._one_at_a_time:
            for attempt in range(self._max_retries + 1):
                try:
                    await ingestion_service.process_document(
                        self._session_factory, self._store, self._embedder, document_id, org_id
                    )
                    return
                except ingestion_service.TransientProcessingError:
                    if attempt == self._max_retries:
                        await self._fail(document_id, org_id, "A temporary problem kept happening.")
                        return
                    delay = self._retry_delay * 2**attempt  # 10s, 20s, 40s
                    logger.warning("Retrying document %s in %ss", document_id, delay)
                    await asyncio.sleep(delay)
                except Exception:
                    logger.exception("Unexpected error while processing document %s", document_id)
                    await self._fail(document_id, org_id, "Unexpected error while processing.")
                    return

    async def _fail(self, document_id: uuid.UUID, org_id: uuid.UUID, message: str) -> None:
        try:
            await ingestion_service.mark_failed(
                self._session_factory, document_id, org_id, f"{message} Try again."
            )
        except Exception:
            logger.exception("Could not mark document %s as failed", document_id)

    async def wait_until_idle(self) -> None:
        """Wait for every queued document to finish (used by tests)."""
        while self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def aclose(self) -> None:
        """On shutdown: stop unfinished jobs (their documents can be reprocessed later)."""
        for task in list(self._tasks):
            task.cancel()
        await asyncio.gather(*list(self._tasks), return_exceptions=True)


def get_document_queue(request: Request) -> DocumentQueue:
    queue: DocumentQueue | None = getattr(request.app.state, "document_queue", None)
    if queue is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Job queue is not set up"
        )
    return queue


DocumentQueueDep = Annotated[DocumentQueue, Depends(get_document_queue)]
