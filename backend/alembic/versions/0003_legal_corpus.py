"""legal_corpus + legal_corpus_chunks (Phase 3 — knowledge base)

Revision ID: 0003_legal_corpus
Revises: 0002_document_chunks
Create Date: 2026-06-17
"""
from alembic import op
import sqlalchemy as sa

from app.core.config import settings

revision = "0003_legal_corpus"
down_revision = "0002_document_chunks"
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
        "legal_corpus",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("source", sa.String(length=128), nullable=False),
        sa.Column("doc_type", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=512), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("url", sa.String(length=1024), nullable=True),
        sa.Column("license", sa.String(length=128), nullable=True),
        sa.Column("content_hash", sa.String(length=40), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_legal_corpus_content_hash", "legal_corpus", ["content_hash"], unique=True
    )

    op.create_table(
        "legal_corpus_chunks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "corpus_id",
            sa.Uuid(),
            sa.ForeignKey("legal_corpus.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", embedding_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_legal_corpus_chunks_corpus_id", "legal_corpus_chunks", ["corpus_id"]
    )

    if is_pg:
        op.execute(
            "CREATE INDEX ix_legal_corpus_chunks_embedding ON legal_corpus_chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    op.drop_table("legal_corpus_chunks")
    op.drop_table("legal_corpus")
