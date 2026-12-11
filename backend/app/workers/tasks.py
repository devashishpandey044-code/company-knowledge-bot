"""Background jobs run by the Celery worker."""

import asyncio
import logging
import uuid
from functools import lru_cache
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.retrieval.embedder import FastEmbedEmbedder
from app.services import ingestion_service
from app.storage.file_store import S3FileStore
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


@lru_cache
def _embedder() -> FastEmbedEmbedder:
    """One model per worker process: loaded once, reused for every job."""
    return FastEmbedEmbedder(get_settings())


async def _run(document_id: uuid.UUID, org_id: uuid.UUID) -> str:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, poolclass=NullPool)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        status = await ingestion_service.process_document(
            session_factory, S3FileStore(settings), _embedder(), document_id, org_id
        )
        return status.value if status is not None else "skipped"
    finally:
        await engine.dispose()


async def _fail(document_id: uuid.UUID, org_id: uuid.UUID, message: str) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        await ingestion_service.mark_failed(session_factory, document_id, org_id, message)
    finally:
        await engine.dispose()


@celery_app.task(bind=True, name="documents.process", max_retries=MAX_RETRIES)
def process_document(self: Any, document_id: str, org_id: str) -> str:
    """Process one uploaded document. Temporary problems are retried with growing waits."""
    doc_id, tenant_id = uuid.UUID(document_id), uuid.UUID(org_id)
    try:
        return asyncio.run(_run(doc_id, tenant_id))
    except ingestion_service.TransientProcessingError as exc:
        if self.request.retries >= MAX_RETRIES:
            asyncio.run(_fail(doc_id, tenant_id, "A temporary problem kept happening. Try again."))
            return "failed"
        delay = 10 * 2**self.request.retries  # 10s, 20s, 40s ("exponential backoff")
        logger.warning("Temporary problem with document %s; retrying in %ss", document_id, delay)
        raise self.retry(exc=exc, countdown=delay) from exc
