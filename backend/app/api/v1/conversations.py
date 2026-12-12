"""Chat endpoints: private conversations, with answers streamed word by word."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app.api.sse import format_sse
from app.core.database import DbSession
from app.core.deps import CurrentMemberDep
from app.llm_gateway.client import LLMDep
from app.quotas.ai_limits import enforce_ai_limits
from app.retrieval.embedder import EmbedderDep
from app.schemas.ask import AskRequest
from app.schemas.chat import ConversationCreate, ConversationDetail, ConversationResponse
from app.services import chat_service

router = APIRouter(prefix="/conversations", tags=["chat"])


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")


@router.post("", response_model=ConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    data: ConversationCreate, member: CurrentMemberDep, db: DbSession
) -> ConversationResponse:
    """Start a new chat. Send {} to have it named after your first question."""
    return await chat_service.create_conversation(db, member.org_id, member.user.id, data.title)


@router.get("", response_model=list[ConversationResponse])
async def list_conversations(member: CurrentMemberDep, db: DbSession) -> list[ConversationResponse]:
    """YOUR chats, most recently used first."""
    return await chat_service.list_user_conversations(db, member.org_id, member.user.id)


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: uuid.UUID, member: CurrentMemberDep, db: DbSession
) -> ConversationDetail:
    """One chat with all its messages and citations."""
    try:
        return await chat_service.get_conversation_detail(
            db, member.org_id, member.user.id, conversation_id
        )
    except chat_service.ConversationNotFoundError:
        raise _not_found() from None


@router.delete("/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID, member: CurrentMemberDep, db: DbSession
) -> Response:
    """Delete one of your chats and all its messages."""
    try:
        await chat_service.delete_conversation(db, member.org_id, member.user.id, conversation_id)
    except chat_service.ConversationNotFoundError:
        raise _not_found() from None
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{conversation_id}/messages",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "A live stream"}},
    dependencies=[Depends(enforce_ai_limits)],
)
async def send_message(
    conversation_id: uuid.UUID,
    data: AskRequest,
    member: CurrentMemberDep,
    db: DbSession,
    embedder: EmbedderDep,
    llm: LLMDep,
) -> StreamingResponse:
    """Ask a question in a chat. The answer arrives as Server-Sent Events:

    - `token`: the next piece of the answer
    - `done`: the saved message id, whether it was answered, and the citations
    - `error`: something went wrong (nothing was saved, so just ask again)
    """
    try:
        turn = await chat_service.start_turn(
            db, embedder, llm, member.org_id, member.user.id, conversation_id, data.question
        )
    except chat_service.ConversationNotFoundError:
        raise _not_found() from None

    events = chat_service.stream_turn(db, llm, turn)
    return StreamingResponse(
        (format_sse(name, payload) async for name, payload in events),
        media_type="text/event-stream",
        # Tell browsers and proxies to pass each piece on immediately, not save it up
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
