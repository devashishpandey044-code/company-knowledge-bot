"""Document processing pipeline. Runs in the background worker, never in a web request."""

import hashlib
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.database import set_tenant
from app.models import Document, DocumentStatus
from app.repositories.document_repository import get_document
from app.storage.file_store import FileStore, StorageError

logger = logging.getLogger(__name__)


class TransientProcessingError(Exception):
    """A temporary problem (e.g. storage is down). The job should be retried later."""


class ProcessingError(Exception):
    """A permanent problem with this document. Retrying won't help."""


async def _ingest(db: AsyncSession, document: Document, data: bytes) -> None:
    """The real work. Tasks 12-13 add: extract text -> split into chunks -> embed -> save.

    For now: an integrity check that the stored file is exactly what was uploaded.
    """
    if hashlib.sha256(data).hexdigest() != document.file_hash:
        raise ProcessingError("The stored file does not match the uploaded file")


async def process_document(
    session_factory: async_sessionmaker[AsyncSession],
    store: FileStore,
    document_id: uuid.UUID,
    org_id: uuid.UUID,
) -> DocumentStatus | None:
    """Move one document through: queued -> processing -> ready (or failed)."""
    async with session_factory() as db:
        await set_tenant(db, org_id)  # the worker obeys Row-Level Security too

        document = await get_document(db, org_id, document_id)
        if document is None:
            logger.info("Document %s no longer exists; skipping", document_id)
            return None
        if document.status == DocumentStatus.READY:
            return DocumentStatus.READY  # already done: a repeated job changes nothing

        document.status = DocumentStatus.PROCESSING
        document.error_message = None
        await db.commit()

        try:
            data = await store.load(document.storage_key)
        except StorageError as exc:
            raise TransientProcessingError(str(exc)) from exc

        try:
            await _ingest(db, document, data)
        except ProcessingError as exc:
            return await _mark_failed(db, org_id, document_id, str(exc))
        except Exception:
            logger.exception("Unexpected error while processing document %s", document_id)
            return await _mark_failed(db, org_id, document_id, "Unexpected error while processing")

        document.status = DocumentStatus.READY
        await db.commit()
        return DocumentStatus.READY


async def _mark_failed(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID, message: str
) -> DocumentStatus:
    await db.rollback()  # throw away any half-finished work
    document = await get_document(db, org_id, document_id)
    if document is not None:
        document.status = DocumentStatus.FAILED
        document.error_message = message[:500]
        await db.commit()
    return DocumentStatus.FAILED


async def mark_failed(
    session_factory: async_sessionmaker[AsyncSession],
    document_id: uuid.UUID,
    org_id: uuid.UUID,
    message: str,
) -> None:
    """Used by the worker when all retries are used up."""
    async with session_factory() as db:
        await set_tenant(db, org_id)
        await _mark_failed(db, org_id, document_id, message)
