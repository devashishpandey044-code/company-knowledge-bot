"""Ask endpoint: questions answered from YOUR company's documents, with citations."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.llm_gateway.client import LLMDep, LLMError
from app.quotas.ai_limits import enforce_ai_limits
from app.retrieval.embedder import EmbedderDep
from app.schemas.ask import AskRequest, AskResponse
from app.services import ask_service

router = APIRouter(prefix="/ask", tags=["ask"])


@router.post("", response_model=AskResponse, dependencies=[Depends(enforce_ai_limits)])
async def ask(
    data: AskRequest,
    member: CurrentMemberDep,
    db: DbSession,
    embedder: EmbedderDep,
    llm: LLMDep,
) -> AskResponse:
    """Ask a question. Answers come only from your company's documents, with citations."""
    try:
        return await ask_service.answer_question(db, embedder, llm, member.org_id, data)
    except LLMError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The AI model is unavailable right now. Please try again shortly.",
        ) from None
