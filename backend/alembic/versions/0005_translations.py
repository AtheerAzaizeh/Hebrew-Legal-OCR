"""translations (Phase 6)

Revision ID: 0005_translations
Revises: 0004_summaries_drafts
Create Date: 2026-06-17
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_translations"
down_revision = "0004_summaries_drafts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "translations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_lang", sa.String(length=8), nullable=False),
        sa.Column("target_lang", sa.String(length=8), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_translations_user_id", "translations", ["user_id"])


def downgrade() -> None:
    op.drop_table("translations")
