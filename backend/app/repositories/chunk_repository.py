"""Database queries for chunks."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ingestion.chunker import TextChunk
from app.models import Chunk


async def delete_chunks_for_document(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID
) -> None:
    await db.execute(delete(Chunk).where(Chunk.org_id == org_id, Chunk.document_id == document_id))


def add_chunks(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    document_id: uuid.UUID,
    chunks: list[TextChunk],
    embeddings: list[list[float]],
) -> None:
    db.add_all(
        Chunk(
            org_id=org_id,
            document_id=document_id,
            chunk_index=chunk.index,
            page_number=chunk.page_number,
            content=chunk.content,
            char_count=len(chunk.content),
            embedding=embedding,
        )
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    )


async def list_chunks(
    db: AsyncSession, org_id: uuid.UUID, document_id: uuid.UUID, *, limit: int, offset: int
) -> list[Chunk]:
    result = await db.execute(
        select(Chunk)
        .where(Chunk.org_id == org_id, Chunk.document_id == document_id)
        .order_by(Chunk.chunk_index)
        .limit(limit)
        .offset(offset)
    )
    return list(result.scalars().all())
