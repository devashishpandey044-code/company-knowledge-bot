"""Chat: private conversations with history, and answers streamed piece by piece."""

import logging
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.graph.retrieval_graph import find_relevant_chunks
from app.llm.citations import I_DONT_KNOW, is_dont_know
from app.llm.prompting import build_answer_messages
from app.llm_gateway.client import ChatLLM, LLMError
from app.llm_gateway.client import Message as PromptMessage
from app.models import Conversation, Message, MessageRole
from app.models.conversation import DEFAULT_TITLE
from app.repositories import conversation_repository as repo
from app.retrieval.embedder import Embedder
from app.retrieval.vector_search import ChunkMatch
from app.schemas.ask import Citation
from app.schemas.chat import ConversationDetail, ConversationResponse, MessageResponse
from app.services.ask_service import build_citations, make_search

logger = logging.getLogger(__name__)

ChatEvent = tuple[str, dict[str, Any]]  # (event name, data), e.g. ("token", {"text": "Hi"})
MODEL_UNAVAILABLE = "The AI model is unavailable right now. Please try again shortly."


class ConversationNotFoundError(Exception):
    """No such conversation for this user (or it belongs to someone else)."""


@dataclass
class ChatTurn:
    """Everything prepared for one question, before the AI starts writing."""

    conversation: Conversation
    question: str
    matches: list[ChunkMatch]
    prompt: list[PromptMessage]
    is_first_question: bool


async def _get_owned(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation:
    conversation = await repo.get_conversation(db, org_id, user_id, conversation_id)
    if conversation is None:
        raise ConversationNotFoundError
    return conversation


async def create_conversation(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, title: str | None
) -> ConversationResponse:
    conversation = repo.add_conversation(
        db, org_id=org_id, user_id=user_id, title=title or DEFAULT_TITLE
    )
    await db.commit()
    return ConversationResponse.model_validate(conversation)


async def list_user_conversations(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID
) -> list[ConversationResponse]:
    conversations = await repo.list_conversations(db, org_id, user_id)
    return [ConversationResponse.model_validate(c) for c in conversations]


async def get_conversation_detail(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> ConversationDetail:
    conversation = await _get_owned(db, org_id, user_id, conversation_id)
    messages = await repo.list_messages(db, org_id, conversation.id)
    return ConversationDetail(
        **ConversationResponse.model_validate(conversation).model_dump(),
        messages=[MessageResponse.model_validate(m) for m in messages],
    )


async def delete_conversation(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> None:
    conversation = await _get_owned(db, org_id, user_id, conversation_id)
    await repo.remove_conversation(db, conversation)
    await db.commit()


async def start_turn(
    db: AsyncSession,
    embedder: Embedder,
    llm: ChatLLM,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    question: str,
) -> ChatTurn:
    """Step 1 (before streaming): check ownership, load history, find helpful chunks."""
    conversation = await _get_owned(db, org_id, user_id, conversation_id)
    history = await repo.recent_messages(
        db, org_id, conversation.id, get_settings().chat_history_messages
    )

    earlier: list[PromptMessage] = [{"role": m.role.value, "content": m.content} for m in history]

    # The self-correcting loop: rewrite a follow-up into a standalone query, search,
    # grade the results, and retry with a reworded query if nothing helpful was found
    result = await find_relevant_chunks(
        llm, make_search(db, embedder, org_id), question, history=earlier
    )
    matches = result.chunks

    prompt = build_answer_messages(question, matches, history=earlier)
    # End the read-only transaction, so no database connection is held while the AI writes
    await db.commit()
    return ChatTurn(conversation, question, matches, prompt, is_first_question=not history)


async def stream_turn(db: AsyncSession, llm: ChatLLM, turn: ChatTurn) -> AsyncIterator[ChatEvent]:
    """Step 2: send the answer piece by piece, then save both messages and send citations."""
    if not turn.matches:
        answer = I_DONT_KNOW  # nothing helpful found: no answer is written, no guessing
        yield "token", {"text": answer}
    else:
        pieces: list[str] = []
        try:
            async for piece in llm.stream(turn.prompt):
                pieces.append(piece)
                yield "token", {"text": piece}
        except LLMError:
            yield "error", {"detail": MODEL_UNAVAILABLE}
            return  # nothing is saved, so the user can simply ask again
        answer = "".join(pieces).strip()

    answered = not is_dont_know(answer)
    citations = build_citations(answer, turn.matches) if answered else []
    try:
        saved = await _save_turn(db, turn, answer, answered, citations)
    except Exception:
        logger.exception("Could not save the chat messages")
        await db.rollback()
        yield "error", {"detail": "The answer could not be saved. Please try again."}
        return

    yield (
        "done",
        {
            "message_id": str(saved.id),
            "answered": answered,
            "citations": [c.model_dump(mode="json") for c in citations],
        },
    )


def _title_from(question: str) -> str:
    return question if len(question) <= 80 else question[:77].rstrip() + "..."


async def _save_turn(
    db: AsyncSession, turn: ChatTurn, answer: str, answered: bool, citations: list[Citation]
) -> Message:
    """Save the question and the answer together: either both are saved, or neither is."""
    conversation = turn.conversation
    repo.add_message(
        db,
        org_id=conversation.org_id,
        conversation_id=conversation.id,
        role=MessageRole.USER,
        content=turn.question,
    )
    assistant_message = repo.add_message(
        db,
        org_id=conversation.org_id,
        conversation_id=conversation.id,
        role=MessageRole.ASSISTANT,
        content=answer,
        citations=[c.model_dump(mode="json") for c in citations],
        answered=answered,
    )
    if turn.is_first_question and conversation.title == DEFAULT_TITLE:
        conversation.title = _title_from(turn.question)
    conversation.updated_at = datetime.now(UTC)  # moves this chat to the top of the list
    await db.commit()
    return assistant_message
