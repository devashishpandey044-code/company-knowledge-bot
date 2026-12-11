"""Vector search: find the chunks whose meaning is closest to a question."""

import uuid
from typing import NamedTuple

from sqlalchemy import Float, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chunk, Document, DocumentStatus


class ChunkMatch(NamedTuple):
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int | None
    content: str
    distance: float  # 0 = same meaning; bigger = less related


async def search_chunks(
    db: AsyncSession, org_id: uuid.UUID, query_vector: list[float], *, top_k: int
) -> list[ChunkMatch]:
    # "<=>" is pgvector's cosine distance operator (it uses the HNSW index)
    distance = Chunk.embedding.op("<=>", return_type=Float)(query_vector)
    result = await db.execute(
        select(
            Chunk.id,
            Chunk.document_id,
            Document.filename,
            Chunk.page_number,
            Chunk.content,
            distance.label("distance"),
        )
        .join(Document, Document.id == Chunk.document_id)
        .where(
            Chunk.org_id == org_id,  # your company only (Row-Level Security also enforces this)
            Document.status == DocumentStatus.READY,  # never search half-processed documents
            Chunk.embedding.is_not(None),
        )
        .order_by(distance)
        .limit(top_k)
    )
    return [ChunkMatch(*row) for row in result.all()]
