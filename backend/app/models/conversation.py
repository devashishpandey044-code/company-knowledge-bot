"""Conversation = one chat thread. Message = one question or answer inside it."""

import enum
import uuid
from typing import Any

from sqlalchemy import BigInteger, Boolean, Enum, ForeignKey, Identity, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

DEFAULT_TITLE = "New chat"


class Conversation(TimestampMixin, Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    # Chats are private: only the person who started one can see it
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), default=DEFAULT_TITLE)


class MessageRole(enum.StrEnum):
    USER = "user"  # the employee's question
    ASSISTANT = "assistant"  # the bot's answer


class Message(TimestampMixin, Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # A number that always goes up: keeps messages in order, even two saved in the same instant
    seq: Mapped[int] = mapped_column(BigInteger, Identity())
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[MessageRole] = mapped_column(
        Enum(
            MessageRole,
            native_enum=False,
            length=20,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    content: Mapped[str] = mapped_column(Text)
    # The citations shown under an answer (JSONB = JSON stored in a searchable binary format)
    citations: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    answered: Mapped[bool | None] = mapped_column(Boolean, default=None)  # answers only
