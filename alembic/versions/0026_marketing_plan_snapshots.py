"""marketing plan snapshots: live sync from the content space

Additive only: one new singleton table, no change to existing tables.
NOTE for publish: the live branch already has 0027 (Sites bridge), so
renumber this to 0028 with down_revision="0027" when applying there.

Revision ID: 0026
Revises: 0025
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "marketing_plan_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "payload", postgresql.JSONB(), nullable=False, server_default="{}"
        ),
        sa.Column(
            "synced_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )


def downgrade() -> None:
    """Development only. Production rollback is a Cloud Run revision rollback."""
    op.drop_table("marketing_plan_snapshots")
