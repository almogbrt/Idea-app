"""growth reviews: weekly reviews with a frozen KPI snapshot

Additive only: one new table, no change to any existing table.

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-17

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0025"
down_revision: str | None = "0024"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "growth_reviews",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column(
            "program_id",
            sa.Uuid(),
            sa.ForeignKey("growth_programs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("week_end", sa.Date(), nullable=False),
        sa.Column("day_index", sa.Integer(), nullable=False),
        sa.Column("checkpoint", sa.String(10), nullable=False, server_default="none"),
        sa.Column("metrics", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("targets_version", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("conclusions", sa.Text(), nullable=True),
        sa.Column("decisions", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(10), nullable=False, server_default="draft"),
        sa.Column("finalized_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("program_id", "week_start", name="uq_growth_reviews_program_week"),
    )
    op.create_index("ix_growth_reviews_user_program", "growth_reviews", ["user_id", "program_id"])


def downgrade() -> None:
    """Development only. Never run against production: it drops review
    history. Production rollback is a Cloud Run revision rollback."""
    op.drop_table("growth_reviews")
