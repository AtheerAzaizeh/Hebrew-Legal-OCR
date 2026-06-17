"""document_chunks table with pgvector embedding column (Phase 2 — RAG)

Revision ID: 0002_document_chunks
Revises: 0001_initial
Create Date: 2026-06-17
"""
from alembic import op
import sqlalchemy as sa

from app.core.config import settings

revision = "0002_document_chunks"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        from pgvector.sqlalchemy import Vector

        embedding_type = Vector(settings.embed_dim)
    else:
        embedding_type = sa.JSON()

    op.create_table(
        "document_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_document_chunks_document_id", "document_chunks", ["document_id"]
    )

    if is_pg:
        # HNSW (cosine) — no training data needed, good recall for ANN search.
        op.execute(
            "CREATE INDEX ix_document_chunks_embedding ON document_chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    op.drop_table("document_chunks")
