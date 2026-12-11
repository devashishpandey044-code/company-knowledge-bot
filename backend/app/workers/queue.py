"""Hands documents to the background worker. Tests swap in a fake queue."""

import asyncio
import logging
import uuid
from typing import Annotated, Protocol

from fastapi import Depends, HTTPException, Request, status
from kombu.exceptions import OperationalError

from app.workers.tasks import process_document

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


def get_document_queue(request: Request) -> DocumentQueue:
    queue: DocumentQueue | None = getattr(request.app.state, "document_queue", None)
    if queue is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Job queue is not set up"
        )
    return queue


DocumentQueueDep = Annotated[DocumentQueue, Depends(get_document_queue)]
