"""Document processing pipeline. Runs in the background worker, never in a web request."""

import asyncio
import hashlib
import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.database import set_tenant
from app.ingestion.chunker import chunk_pages
from app.ingestion.extractors import ExtractionError, extract_pages
from app.models import Document, DocumentStatus
from app.repositories.chunk_repository import add_chunks, delete_chunks_for_document
from app.repositories.document_repository import get_document
from app.retrieval.embedder import Embedder
from app.storage.file_store import FileStore, StorageError

logger = logging.getLogger(__name__)


class TransientProcessingError(Exception):
    """A temporary problem (e.g. storage or the model is unavailable). Retry later."""


class ProcessingError(Exception):
    """A permanent problem with this document. Retrying won't help."""


async def _ingest(db: AsyncSession, document: Document, data: bytes, embedder: Embedder) -> None:
    """Check the file, extract text, chunk it, embed the chunks, and save everything."""
    if hashlib.sha256(data).hexdigest() != document.file_hash:
        raise ProcessingError("The stored file does not match the uploaded file")

    try:
        pages = extract_pages(data, document.content_type)
    except ExtractionError as exc:
        raise ProcessingError(str(exc)) from exc

    settings = get_settings()
    chunks = chunk_pages(pages, settings.chunk_size_chars, settings.chunk_overlap_chars)
    if not chunks:
        raise ProcessingError(
            "No readable text found. Scanned (image-only) PDFs are not supported yet."
        )

    try:
        # The model uses the CPU heavily, so run it in a thread
        embeddings = await asyncio.to_thread(
            embedder.embed_documents, [chunk.content for chunk in chunks]
        )
    except Exception as exc:
        logger.exception("Embedding failed for document %s", document.id)
        raise TransientProcessingError("The embedding model is unavailable") from exc

    # Reprocessing replaces the old chunks instead of adding duplicates
    await delete_chunks_for_document(db, document.org_id, document.id)
    add_chunks(
        db,
        org_id=document.org_id,
        document_id=document.id,
        chunks=chunks,
        embeddings=embeddings,
    )

    is_paged = any(page.page_number is not None for page in pages)
    document.page_count = len(pages) if is_paged else None
    document.chunk_count = len(chunks)


async def process_document(
    session_factory: async_sessionmaker[AsyncSession],
    store: FileStore,
    embedder: Embedder,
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
            await _ingest(db, document, data, embedder)
        except TransientProcessingError:
            await db.rollback()  # keep "processing"; the worker will retry
            raise
        except ProcessingError as exc:
            return await _mark_failed(db, org_id, document_id, str(exc))
        except Exception:
            logger.exception("Unexpected error while processing document %s", document_id)
            return await _mark_failed(db, org_id, document_id, "Unexpected error while processing")

        # Chunks, embeddings and the "ready" status are saved together in ONE transaction
        document.status = DocumentStatus.READY
        await db.commit()
        return DocumentStatus.READY


async def _mark_failed(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID, message: str
) -> DocumentStatus:
    await db.rollback()  # throw away any half-saved chunks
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
