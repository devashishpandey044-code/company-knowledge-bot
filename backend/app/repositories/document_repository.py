"""Database queries for documents. Every query also filters by org_id (RLS is the backup)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document


def add_document(
    db: AsyncSession,
    *,
    document_id: uuid.UUID,
    org_id: uuid.UUID,
    uploaded_by: uuid.UUID,
    filename: str,
    content_type: str,
    size_bytes: int,
    file_hash: str,
    storage_key: str,
) -> Document:
    document = Document(
        id=document_id,
        org_id=org_id,
        uploaded_by=uploaded_by,
        filename=filename,
        content_type=content_type,
        size_bytes=size_bytes,
        file_hash=file_hash,
        storage_key=storage_key,
    )
    db.add(document)
    return document


async def get_document_by_hash(
    db: AsyncSession, org_id: uuid.UUID, file_hash: str
) -> Document | None:
    result = await db.execute(
        select(Document).where(Document.org_id == org_id, Document.file_hash == file_hash)
    )
    return result.scalar_one_or_none()


async def get_document(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID
) -> Document | None:
    result = await db.execute(
        select(Document).where(Document.org_id == org_id, Document.id == document_id)
    )
    return result.scalar_one_or_none()


async def list_documents(db: AsyncSession, org_id: uuid.UUID) -> list[Document]:
    result = await db.execute(
        select(Document).where(Document.org_id == org_id).order_by(Document.created_at.desc())
    )
    return list(result.scalars().all())


async def remove_document(db: AsyncSession, document: Document) -> None:
    await db.delete(document)
