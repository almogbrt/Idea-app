"""growth budget: marketing expenses and versioned targets

Additive only: two new tables, no change to any existing table.

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-17

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_TS = sa.DateTime(timezone=True)
_MONEY = sa.Numeric(12, 2)


def upgrade() -> None:
    op.create_table(
        "marketing_expenses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        # NO ACTION on purpose: a program with expenses must not disappear
        # silently with its spending history.
        sa.Column(
            "program_id", sa.Uuid(), sa.ForeignKey("growth_programs.id"), nullable=False
        ),
        sa.Column(
            "campaign_id",
            sa.Uuid(),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("expense_type", sa.String(20), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("amount_net", _MONEY, nullable=False),
        sa.Column("vat_amount", _MONEY, nullable=False, server_default="0"),
        sa.Column("charge_date", sa.Date(), nullable=True),
        sa.Column("paid_date", sa.Date(), nullable=True),
        sa.Column("paid_amount", _MONEY, nullable=True),
        sa.Column("reference", sa.Text(), nullable=True),
        sa.Column("external_ref", sa.String(255), nullable=True),
        sa.Column("archived_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_marketing_expenses_user_program", "marketing_expenses", ["user_id", "program_id"]
    )
    op.create_index("ix_marketing_expenses_campaign_id", "marketing_expenses", ["campaign_id"])
    op.create_index(
        "ix_marketing_expenses_user_charge", "marketing_expenses", ["user_id", "charge_date"]
    )

    # Append-only: editing a target writes a new version, never an UPDATE.
    op.create_table(
        "growth_targets",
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
        sa.Column("metric", sa.String(40), nullable=False),
        sa.Column("period", sa.String(20), nullable=False),
        sa.Column("target_value", sa.Numeric(14, 2), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint(
            "program_id", "version", "metric", "period", name="uq_growth_targets_version_cell"
        ),
    )
    op.create_index("ix_growth_targets_program_version", "growth_targets", ["program_id", "version"])


def downgrade() -> None:
    """Development only. Never run against production: it drops spending and
    target history. Production rollback is a Cloud Run revision rollback — the
    previous code simply ignores these tables."""
    op.drop_table("growth_targets")
    op.drop_table("marketing_expenses")
