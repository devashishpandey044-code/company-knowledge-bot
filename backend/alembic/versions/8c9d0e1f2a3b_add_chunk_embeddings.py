"""add chunk embeddings with an HNSW index

Revision ID: 8c9d0e1f2a3b
Revises: 7b8c9d0e1f2a
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

revision: str = "8c9d0e1f2a3b"
down_revision: str | None = "7b8c9d0e1f2a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Make sure the pgvector extension is switched on (safe if it already is)
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # 384 numbers per chunk (bge-small-en-v1.5)
    op.execute("ALTER TABLE chunks ADD COLUMN embedding vector(384)")
    # HNSW index for fast nearest-neighbour search by cosine distance (the <=> operator)
    op.execute(
        "CREATE INDEX ix_chunks_embedding_hnsw ON chunks "
        "USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_chunks_embedding_hnsw")
    op.execute("ALTER TABLE chunks DROP COLUMN IF EXISTS embedding")
