"""Search logic: question -> vector -> closest chunks in YOUR company's documents."""

import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import search_chunks
from app.schemas.search import SearchRequest, SearchResponse, SearchResult


async def search_documents(
    db: AsyncSession, embedder: Embedder, org_id: uuid.UUID, data: SearchRequest
) -> SearchResponse:
    # Embedding uses the CPU heavily: run it in a thread so other requests aren't blocked
    query_vector = await asyncio.to_thread(embedder.embed_query, data.query)
    matches = await search_chunks(db, org_id, query_vector, top_k=data.top_k)
    return SearchResponse(
        query=data.query,
        results=[
            SearchResult(
                chunk_id=match.chunk_id,
                document_id=match.document_id,
                filename=match.filename,
                page_number=match.page_number,
                content=match.content,
                score=round(1 - match.distance, 4),
            )
            for match in matches
        ],
    )
