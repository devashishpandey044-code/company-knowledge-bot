"""Chunk endpoints: see how a document was split up."""

import uuid
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.schemas.documents import ChunkResponse
from app.services import chunk_service
from app.services.document_service import DocumentNotFoundError

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get("/{document_id}/chunks", response_model=list[ChunkResponse])
async def list_document_chunks(
    document_id: uuid.UUID,
    member: CurrentMemberDep,
    db: DbSession,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ChunkResponse]:
    """The chunks of one document, in order (page through them with limit/offset)."""
    try:
        return await chunk_service.list_document_chunks(
            db, member.org_id, document_id, limit=limit, offset=offset
        )
    except DocumentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found"
        ) from None
