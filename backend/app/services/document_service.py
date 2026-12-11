"""Document logic: validate uploads, store files, queue processing, list and delete."""

import hashlib
import logging
import re
import uuid
from pathlib import PurePosixPath

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Document, DocumentStatus
from app.repositories.document_repository import (
    add_document,
    get_document,
    get_document_by_hash,
    list_documents,
    remove_document,
)
from app.schemas.documents import DocumentResponse
from app.storage.file_store import FileStore, StorageError
from app.workers.queue import DocumentQueue

logger = logging.getLogger(__name__)

# File extension -> content type. We decide the type ourselves; the browser's claim is ignored.
ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
    ".md": "text/markdown",
}


class UnsupportedFileError(Exception):
    """Wrong file type, fake content, or empty file."""


class FileTooLargeError(Exception):
    """The file is bigger than the allowed size."""


class DuplicateDocumentError(Exception):
    """This exact file was already uploaded to this organization."""


class DocumentNotFoundError(Exception):
    """No such document in this organization."""


class DocumentBusyError(Exception):
    """The document is being processed right now."""


def safe_filename(filename: str) -> str:
    """Keep only the file name (no folders) and replace unusual characters."""
    name = PurePosixPath(filename.replace("\\", "/")).name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", name).strip("._")
    return cleaned[:200] or "document"


def validate_upload(filename: str, data: bytes, max_bytes: int) -> tuple[str, str]:
    """Check an upload. Returns (safe file name, content type) or raises an error."""
    if not data:
        raise UnsupportedFileError("The file is empty")
    if len(data) > max_bytes:
        raise FileTooLargeError

    name = safe_filename(filename)
    extension = PurePosixPath(name).suffix.lower()
    content_type = ALLOWED_TYPES.get(extension)
    if content_type is None:
        raise UnsupportedFileError(f"Allowed file types: {', '.join(ALLOWED_TYPES)}")

    # Check the real content ("magic bytes"), not just the name
    if extension == ".pdf" and not data.startswith(b"%PDF-"):
        raise UnsupportedFileError("This is not a valid PDF file")
    if extension == ".docx" and not data.startswith(b"PK\x03\x04"):
        raise UnsupportedFileError("This is not a valid DOCX file")
    if extension in {".txt", ".md"}:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise UnsupportedFileError("Text files must be UTF-8 encoded") from exc

    return name, content_type


async def upload_document(
    db: AsyncSession,
    store: FileStore,
    queue: DocumentQueue,
    *,
    org_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    filename: str,
    data: bytes,
) -> DocumentResponse:
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    name, content_type = validate_upload(filename, data, max_bytes)

    file_hash = hashlib.sha256(data).hexdigest()  # the file's fingerprint
    if await get_document_by_hash(db, org_id, file_hash) is not None:
        raise DuplicateDocumentError

    document_id = uuid.uuid4()
    storage_key = f"org_{org_id}/{document_id}/{name}"
    await store.save(storage_key, data, content_type)  # raises StorageError if storage is down

    document = add_document(
        db,
        document_id=document_id,
        org_id=org_id,
        uploaded_by=uploaded_by,
        filename=name,
        content_type=content_type,
        size_bytes=len(data),
        file_hash=file_hash,
        storage_key=storage_key,
    )
    try:
        await db.commit()
    except IntegrityError as exc:
        # The same file was uploaded twice at the same moment: undo, and remove the extra copy
        await db.rollback()
        await _delete_file_quietly(store, storage_key)
        raise DuplicateDocumentError from exc

    await db.refresh(document)  # load values the database filled in (created_at)
    await queue.enqueue(document.id, org_id)  # hand it to the background worker
    return DocumentResponse.model_validate(document)


async def reprocess_org_document(
    db: AsyncSession, queue: DocumentQueue, org_id: uuid.UUID, document_id: uuid.UUID
) -> DocumentResponse:
    """Put a document back in line (e.g. after it failed, or the queue was down)."""
    document = await _get_or_raise(db, org_id, document_id)
    if document.status == DocumentStatus.PROCESSING:
        raise DocumentBusyError
    document.status = DocumentStatus.QUEUED
    document.error_message = None
    await db.commit()
    await db.refresh(document)
    await queue.enqueue(document.id, org_id)
    return DocumentResponse.model_validate(document)


async def list_org_documents(db: AsyncSession, org_id: uuid.UUID) -> list[DocumentResponse]:
    documents = await list_documents(db, org_id)
    return [DocumentResponse.model_validate(document) for document in documents]


async def get_org_document(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID
) -> DocumentResponse:
    document = await _get_or_raise(db, org_id, document_id)
    return DocumentResponse.model_validate(document)


async def delete_org_document(
    db: AsyncSession, store: FileStore, org_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    document = await _get_or_raise(db, org_id, document_id)
    storage_key = document.storage_key
    await remove_document(db, document)
    await db.commit()
    await _delete_file_quietly(store, storage_key)


async def _get_or_raise(db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID) -> Document:
    document = await get_document(db, org_id, document_id)
    if document is None:
        raise DocumentNotFoundError
    return document


async def _delete_file_quietly(store: FileStore, storage_key: str) -> None:
    try:
        await store.delete(storage_key)
    except StorageError:
        logger.warning("Could not delete stored file %s (left for cleanup)", storage_key)
