"""document_summaries + drafts (Phase 4 & 5)

Revision ID: 0004_summaries_drafts
Revises: 0003_legal_corpus
Create Date: 2026-06-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_summaries_drafts"
down_revision = "0003_legal_corpus"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_summaries",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("key_points", sa.Text(), nullable=False),
        sa.Column("risks", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_document_summaries_document_id",
        "document_summaries",
        ["document_id"],
        unique=True,
    )

    op.create_table(
        "drafts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("doc_type", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False, server_default="טיוטה"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_drafts_user_id", "drafts", ["user_id"])


def downgrade() -> None:
    op.drop_table("drafts")
    op.drop_table("document_summaries")
