"""Chunk logic."""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.chunk_repository import list_chunks
from app.repositories.document_repository import get_document
from app.schemas.documents import ChunkResponse
from app.services.document_service import DocumentNotFoundError


async def list_document_chunks(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID, *, limit: int, offset: int
) -> list[ChunkResponse]:
    if await get_document(db, org_id, document_id) is None:
        raise DocumentNotFoundError
    chunks = await list_chunks(db, org_id, document_id, limit=limit, offset=offset)
    return [ChunkResponse.model_validate(chunk) for chunk in chunks]
