"""growth deals: service catalog, deals, payment schedule, payment links, costs

Additive only: five new tables, no change to any existing table.

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-17

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None

_TS = sa.DateTime(timezone=True)
_MONEY = sa.Numeric(12, 2)


def _user_fk() -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(
        "user_id",
        sa.Uuid(),
        sa.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )


def _optional_fk(name: str, target: str) -> sa.Column:  # type: ignore[type-arg]
    return sa.Column(name, sa.Uuid(), sa.ForeignKey(target, ondelete="SET NULL"), nullable=True)


def upgrade() -> None:
    op.create_table(
        "growth_services",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("list_price_net", _MONEY, nullable=True),
        sa.Column("billing", sa.String(20), nullable=False, server_default="one_time"),
        sa.Column("default_months", sa.Integer(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "code", name="uq_growth_services_user_code"),
    )

    op.create_table(
        "deals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        # NO ACTION on purpose: a client with deals must not be deleted.
        sa.Column("client_id", sa.Uuid(), sa.ForeignKey("clients.id"), nullable=False),
        _optional_fk("lead_id", "leads.id"),
        _optional_fk("project_id", "projects.id"),
        _optional_fk("program_id", "growth_programs.id"),
        _optional_fk("service_id", "growth_services.id"),
        _optional_fk("campaign_id", "campaigns.id"),
        sa.Column("source", sa.String(20), nullable=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("price_net", _MONEY, nullable=False),
        sa.Column("vat_rate", sa.Numeric(5, 4), nullable=False, server_default="0.18"),
        sa.Column("status", sa.String(20), nullable=False, server_default="open"),
        sa.Column("expected_close_date", sa.Date(), nullable=True),
        sa.Column("closed_at", _TS, nullable=True),
        sa.Column("payment_terms", sa.Text(), nullable=True),
        sa.Column("cancelled_at", _TS, nullable=True),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("trello_card_id", sa.String(64), nullable=True),
        sa.Column("archived_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_deals_user_status", "deals", ["user_id", "status"])
    op.create_index("ix_deals_user_closed", "deals", ["user_id", "closed_at"])
    op.create_index("ix_deals_client_id", "deals", ["client_id"])
    op.create_index("ix_deals_lead_id", "deals", ["lead_id"])
    op.create_index("ix_deals_program_id", "deals", ["program_id"])

    op.create_table(
        "deal_payment_schedule",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "deal_id", sa.Uuid(), sa.ForeignKey("deals.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("amount_net", _MONEY, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_deal_payment_schedule_deal_due", "deal_payment_schedule", ["deal_id", "due_date"]
    )

    op.create_table(
        "payment_links",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column("deal_id", sa.Uuid(), sa.ForeignKey("deals.id"), nullable=False),
        _optional_fk("schedule_item_id", "deal_payment_schedule.id"),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("external_id", sa.String(128), nullable=True),
        sa.Column("document_type", sa.Integer(), nullable=True),
        sa.Column("document_number", sa.String(64), nullable=True),
        sa.Column("amount_gross", _MONEY, nullable=False),
        sa.Column("amount_net", _MONEY, nullable=False),
        sa.Column("paid_at", sa.Date(), nullable=False),
        sa.Column("reference", sa.Text(), nullable=True),
        _optional_fk("reconciled_with_id", "payment_links.id"),
        sa.Column("archived_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint(
            "user_id", "source", "external_id", "deal_id", name="uq_payment_links_external"
        ),
    )
    op.create_index("ix_payment_links_deal_id", "payment_links", ["deal_id"])
    op.create_index(
        "ix_payment_links_user_external", "payment_links", ["user_id", "source", "external_id"]
    )
    op.create_index("ix_payment_links_user_paid", "payment_links", ["user_id", "paid_at"])

    op.create_table(
        "deal_costs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "deal_id", sa.Uuid(), sa.ForeignKey("deals.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("hours", sa.Numeric(8, 2), nullable=True),
        sa.Column("hourly_value", _MONEY, nullable=True),
        sa.Column("amount_net", _MONEY, nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_deal_costs_deal_id", "deal_costs", ["deal_id"])


def downgrade() -> None:
    """Development only. Never run against production: it drops deal and
    payment data. Production rollback is a Cloud Run revision rollback — the
    previous code simply ignores these tables."""
    op.drop_table("deal_costs")
    op.drop_table("payment_links")
    op.drop_table("deal_payment_schedule")
    op.drop_table("deals")
    op.drop_table("growth_services")
