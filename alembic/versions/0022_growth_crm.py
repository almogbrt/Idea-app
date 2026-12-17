"""growth crm: programs, campaigns, leads, lead history and activities

Additive only: five new tables, no change to any existing table.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-17

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: str | None = "0021"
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


def upgrade() -> None:
    op.create_table(
        "growth_programs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("duration_days", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("vat_rate", sa.Numeric(5, 4), nullable=False, server_default="0.18"),
        sa.Column(
            "settings",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_growth_programs_user_id", "growth_programs", ["user_id"])

    op.create_table(
        "campaigns",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column(
            "program_id",
            sa.Uuid(),
            sa.ForeignKey("growth_programs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("channel", sa.String(30), nullable=False),
        sa.Column("is_paid", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(20), nullable=False, server_default="planned"),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("planned_budget_net", _MONEY, nullable=True),
        sa.Column("external_ref", sa.String(255), nullable=True),
        sa.Column("archived_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_campaigns_user_id", "campaigns", ["user_id"])
    op.create_index("ix_campaigns_program_id", "campaigns", ["program_id"])

    op.create_table(
        "leads",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column(
            "program_id",
            sa.Uuid(),
            sa.ForeignKey("growth_programs.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "campaign_id",
            sa.Uuid(),
            sa.ForeignKey("campaigns.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "client_id",
            sa.Uuid(),
            sa.ForeignKey("clients.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "duplicate_of_id",
            sa.Uuid(),
            sa.ForeignKey("leads.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("business_name", sa.String(255), nullable=True),
        sa.Column("phone_raw", sa.String(50), nullable=True),
        sa.Column("phone_normalized", sa.String(32), nullable=True),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("received_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("source", sa.String(20), nullable=False),
        sa.Column("channel", sa.String(50), nullable=True),
        sa.Column("ad_name", sa.String(255), nullable=True),
        sa.Column("service_interest", sa.String(255), nullable=True),
        sa.Column("quality", sa.String(20), nullable=False, server_default="unknown"),
        sa.Column("status", sa.String(30), nullable=False, server_default="new"),
        sa.Column("potential_value_net", _MONEY, nullable=True),
        sa.Column("last_contact_at", _TS, nullable=True),
        sa.Column("next_follow_up_at", _TS, nullable=True),
        sa.Column("disqualify_reason", sa.Text(), nullable=True),
        sa.Column("lost_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("trello_card_id", sa.String(64), nullable=True),
        sa.Column("archived_at", _TS, nullable=True),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_leads_user_status", "leads", ["user_id", "status"])
    op.create_index("ix_leads_user_phone", "leads", ["user_id", "phone_normalized"])
    op.create_index("ix_leads_user_email", "leads", ["user_id", "email"])
    op.create_index("ix_leads_user_follow_up", "leads", ["user_id", "next_follow_up_at"])
    op.create_index("ix_leads_user_received", "leads", ["user_id", "received_at"])
    op.create_index("ix_leads_campaign_id", "leads", ["campaign_id"])
    op.create_index("ix_leads_program_id", "leads", ["program_id"])
    op.create_index("ix_leads_client_id", "leads", ["client_id"])

    op.create_table(
        "lead_status_changes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column(
            "lead_id",
            sa.Uuid(),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sequence", sa.BigInteger(), sa.Identity(), nullable=False, unique=True),
        sa.Column("from_status", sa.String(30), nullable=True),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("changed_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_lead_status_changes_lead_sequence", "lead_status_changes", ["lead_id", "sequence"]
    )

    op.create_table(
        "lead_activities",
        sa.Column("id", sa.Uuid(), primary_key=True),
        _user_fk(),
        sa.Column(
            "lead_id",
            sa.Uuid(),
            sa.ForeignKey("leads.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "client_id",
            sa.Uuid(),
            sa.ForeignKey("clients.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("kind", sa.String(20), nullable=False),
        sa.Column("occurred_at", _TS, nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("created_at", _TS, nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_lead_activities_lead_occurred", "lead_activities", ["lead_id", "occurred_at"]
    )
    op.create_index("ix_lead_activities_client_id", "lead_activities", ["client_id"])


def downgrade() -> None:
    """Development only. Never run against production: it drops GROWTH data.
    Production rollback is a Cloud Run revision rollback — the previous code
    simply ignores these tables."""
    op.drop_table("lead_activities")
    op.drop_table("lead_status_changes")
    op.drop_table("leads")
    op.drop_table("campaigns")
    op.drop_table("growth_programs")
