"""Search endpoint."""

from fastapi import APIRouter

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.retrieval.embedder import EmbedderDep
from app.schemas.search import SearchRequest, SearchResponse
from app.services import search_service

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
async def search(
    data: SearchRequest, member: CurrentMemberDep, db: DbSession, embedder: EmbedderDep
) -> SearchResponse:
    """Find the passages in YOUR company's documents that best match a question."""
    return await search_service.search_documents(db, embedder, member.org_id, data)
