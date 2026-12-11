"""Chunk = one small piece of a document's text. Search and answers work on chunks."""

import uuid

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin

# bge-small-en-v1.5 turns any text into a list of 384 numbers
EMBEDDING_DIM = 384


class Chunk(TimestampMixin, Base):
    __tablename__ = "chunks"
    __table_args__ = (
        UniqueConstraint("document_id", "chunk_index", name="uq_chunks_document_index"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"), index=True
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer)  # 0, 1, 2... order within the document
    page_number: Mapped[int | None] = mapped_column(Integer, default=None)  # None for DOCX/TXT
    content: Mapped[str] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(Integer)
    # deferred=True: vectors are big, so only load them when explicitly needed
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(EMBEDDING_DIM), default=None, deferred=True
    )
