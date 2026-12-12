"""Database queries for chats. Every query filters by org_id (RLS is the backup)."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation, Message, MessageRole


def add_conversation(
    db: AsyncSession, *, org_id: uuid.UUID, user_id: uuid.UUID, title: str
) -> Conversation:
    conversation = Conversation(org_id=org_id, user_id=user_id, title=title)
    db.add(conversation)
    return conversation


async def get_conversation(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> Conversation | None:
    """Only finds the conversation if it belongs to THIS user in THIS organization."""
    result = await db.execute(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.org_id == org_id,
            Conversation.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def list_conversations(
    db: AsyncSession, org_id: uuid.UUID, user_id: uuid.UUID
) -> list[Conversation]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.org_id == org_id, Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())


async def remove_conversation(db: AsyncSession, conversation: Conversation) -> None:
    await db.delete(conversation)  # its messages are deleted too (ON DELETE CASCADE)


async def list_messages(
    db: AsyncSession, org_id: uuid.UUID, conversation_id: uuid.UUID
) -> list[Message]:
    result = await db.execute(
        select(Message)
        .where(Message.org_id == org_id, Message.conversation_id == conversation_id)
        .order_by(Message.seq)
    )
    return list(result.scalars().all())


async def recent_messages(
    db: AsyncSession, org_id: uuid.UUID, conversation_id: uuid.UUID, limit: int
) -> list[Message]:
    """The last `limit` messages, oldest first."""
    result = await db.execute(
        select(Message)
        .where(Message.org_id == org_id, Message.conversation_id == conversation_id)
        .order_by(Message.seq.desc())
        .limit(limit)
    )
    return list(reversed(result.scalars().all()))


def add_message(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    conversation_id: uuid.UUID,
    role: MessageRole,
    content: str,
    citations: list[dict[str, Any]] | None = None,
    answered: bool | None = None,
) -> Message:
    message = Message(
        org_id=org_id,
        conversation_id=conversation_id,
        role=role,
        content=content,
        citations=citations or [],
        answered=answered,
    )
    db.add(message)
    return message
