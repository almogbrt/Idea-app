"""SQLAlchemy ORM models — the only place the Postgres schema is defined.

Domain entities (`app/domain/entities.py`) stay framework-free; repository
adapters in this package translate between these ORM rows and domain
dataclasses at the boundary.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

EMBEDDING_DIMENSIONS = 1536

_TIMESTAMPTZ = DateTime(timezone=True)


class Base(DeclarativeBase):
    pass


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    google_sub: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class OAuthTokenModel(Base):
    __tablename__ = "oauth_tokens"
    __table_args__ = (Index("ix_oauth_tokens_user_provider", "user_id", "provider", unique=True),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    provider: Mapped[str] = mapped_column(String(50))
    access_token_enc: Mapped[str] = mapped_column(String)
    refresh_token_enc: Mapped[str | None] = mapped_column(String, nullable=True)
    scopes: Mapped[list[str]] = mapped_column(JSONB, default=list)
    expiry: Mapped[datetime] = mapped_column(_TIMESTAMPTZ)
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class ConversationModel(Base):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())

    messages: Mapped[list[MessageModel]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="MessageModel.sequence",
    )


class MessageModel(Base):
    """`sequence` (not `created_at`) is the ordering key: Postgres's `now()` is
    frozen for the duration of a transaction, so several messages persisted in
    the same transaction can share an identical `created_at` — a monotonic
    identity column is the only reliable way to preserve insertion order."""

    __tablename__ = "messages"
    __table_args__ = (Index("ix_messages_conversation_sequence", "conversation_id", "sequence"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("conversations.id", ondelete="CASCADE")
    )
    sequence: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column()
    tool_calls: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    tool_call_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())

    conversation: Mapped[ConversationModel] = relationship(back_populates="messages")


class MemoryRecordModel(Base):
    __tablename__ = "memory_records"
    __table_args__ = (Index("ix_memory_records_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column()
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))
    record_metadata: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class AgentExecutionModel(Base):
    __tablename__ = "agent_executions"
    __table_args__ = (Index("ix_agent_executions_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    agent_name: Mapped[str] = mapped_column(String(100))
    tool_name: Mapped[str] = mapped_column(String(150))
    input: Mapped[dict[str, Any]] = mapped_column(JSONB)
    output: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(20))
    latency_ms: Mapped[int] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class ClientModel(Base):
    __tablename__ = "clients"
    __table_args__ = (Index("ix_clients_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(nullable=True)
    logo_file_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    trello_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), server_default="active")
    engagement: Mapped[str | None] = mapped_column(String(16), nullable=True)


class ClientAttachmentModel(Base):
    __tablename__ = "client_attachments"
    __table_args__ = (Index("ix_client_attachments_client_id", "client_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    file_id: Mapped[str] = mapped_column(String(255))
    filename: Mapped[str] = mapped_column(String(500))
    web_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class IncomeClientLinkModel(Base):
    """Legacy and unused: it held manual Green Invoice client links, and the
    Green Invoice integration was removed on 2026-12-17. The model stays so
    the ORM metadata matches the database; dropping the table is a separate,
    destructive migration that needs Almog's approval."""

    __tablename__ = "income_client_links"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "green_invoice_client_id", name="uq_income_client_links_user_gi_client"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    green_invoice_client_id: Mapped[str] = mapped_column(String(255))
    green_invoice_client_name: Mapped[str] = mapped_column(String(500))
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class ProjectModel(Base):
    __tablename__ = "projects"
    __table_args__ = (Index("ix_projects_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255))
    type: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class TaskModel(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_user_id", "user_id"),
        Index("ix_tasks_project_id", "project_id"),
        Index("ix_tasks_client_id", "client_id"),
        Index("uq_tasks_user_trello_card", "user_id", "trello_card_id", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )
    due_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True
    )
    start_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    timer_started_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    deliverable: Mapped[str | None] = mapped_column(nullable=True)
    estimated_minutes: Mapped[int | None] = mapped_column(nullable=True)
    importance: Mapped[str | None] = mapped_column(String(20), nullable=True)
    goal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("goals.id", ondelete="SET NULL"), nullable=True
    )
    next_step: Mapped[str | None] = mapped_column(nullable=True)
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    urgency: Mapped[str | None] = mapped_column(String(20), nullable=True)
    trello_card_id: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ThoughtModel(Base):
    __tablename__ = "thoughts"
    __table_args__ = (Index("ix_thoughts_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    content: Mapped[str] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class WhatsAppMessageModel(Base):
    """`sequence` (not `created_at`) is the ordering key — see `MessageModel`
    above: Postgres's `now()` is frozen for the duration of a transaction, so
    several messages logged in the same transaction (e.g. a webhook batch)
    can share an identical `created_at`."""

    __tablename__ = "whatsapp_messages"
    __table_args__ = (
        Index("ix_whatsapp_messages_user_id", "user_id"),
        Index("ix_whatsapp_messages_phone_sequence", "phone_number", "sequence"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    phone_number: Mapped[str] = mapped_column(String(32))
    sequence: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True, nullable=False)
    direction: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class NotificationModel(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_id", "user_id"),
        Index("ix_notifications_kind_related_id", "kind", "related_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(50))
    related_id: Mapped[uuid.UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(255))
    body: Mapped[str] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)


class GoalModel(Base):
    __tablename__ = "goals"
    __table_args__ = (Index("ix_goals_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class DailyPlanModel(Base):
    __tablename__ = "daily_plans"
    __table_args__ = (
        Index("ix_daily_plans_user_id", "user_id"),
        UniqueConstraint("user_id", "plan_date", name="uq_daily_plans_user_id_plan_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    plan_date: Mapped[date] = mapped_column(Date)
    main_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    secondary_task_id_1: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    secondary_task_id_2: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    is_locked: Mapped[bool] = mapped_column(Boolean, server_default="false")
    locked_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    carry_over_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class FocusSessionModel(Base):
    __tablename__ = "focus_sessions"
    __table_args__ = (
        Index("ix_focus_sessions_user_id", "user_id"),
        Index("ix_focus_sessions_daily_plan_id", "daily_plan_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    task_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    daily_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("daily_plans.id", ondelete="CASCADE")
    )
    started_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)
    stuck_reason: Mapped[str | None] = mapped_column(String(20), nullable=True)


class DailyPlanSwapModel(Base):
    __tablename__ = "daily_plan_swaps"
    __table_args__ = (Index("ix_daily_plan_swaps_daily_plan_id", "daily_plan_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    daily_plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("daily_plans.id", ondelete="CASCADE")
    )
    bumped_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    new_task_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


# --- GROWTH module (migration 0022) ------------------------------------------
# Money columns are Numeric(12, 2) and always before VAT ("_net") unless named
# otherwise. Rows are archived (`archived_at`), never hard-deleted.

_MONEY = Numeric(12, 2)


class GrowthProgramModel(Base):
    __tablename__ = "growth_programs"
    __table_args__ = (Index("ix_growth_programs_user_id", "user_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(255))
    start_date: Mapped[date] = mapped_column(Date)
    duration_days: Mapped[int] = mapped_column(Integer, server_default="60")
    status: Mapped[str] = mapped_column(String(20), server_default="draft")
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), server_default="0.18")
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    notes: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class CampaignModel(Base):
    __tablename__ = "campaigns"
    __table_args__ = (
        Index("ix_campaigns_user_id", "user_id"),
        Index("ix_campaigns_program_id", "program_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    program_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("growth_programs.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255))
    channel: Mapped[str] = mapped_column(String(30))
    is_paid: Mapped[bool] = mapped_column(Boolean, server_default="false")
    status: Mapped[str] = mapped_column(String(20), server_default="planned")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_budget_net: Mapped[Decimal | None] = mapped_column(_MONEY, nullable=True)
    external_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class LeadModel(Base):
    __tablename__ = "leads"
    __table_args__ = (
        Index("ix_leads_user_status", "user_id", "status"),
        Index("ix_leads_user_phone", "user_id", "phone_normalized"),
        Index("ix_leads_user_email", "user_id", "email"),
        Index("ix_leads_user_follow_up", "user_id", "next_follow_up_at"),
        Index("ix_leads_user_received", "user_id", "received_at"),
        Index("ix_leads_campaign_id", "campaign_id"),
        Index("ix_leads_program_id", "program_id"),
        Index("ix_leads_client_id", "client_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    program_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("growth_programs.id", ondelete="SET NULL"), nullable=True
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True
    )
    duplicate_of_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255))
    business_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    phone_raw: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phone_normalized: Mapped[str | None] = mapped_column(String(32), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    received_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    source: Mapped[str] = mapped_column(String(20))
    channel: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ad_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    service_interest: Mapped[str | None] = mapped_column(String(255), nullable=True)
    quality: Mapped[str] = mapped_column(String(20), server_default="unknown")
    status: Mapped[str] = mapped_column(String(30), server_default="new")
    potential_value_net: Mapped[Decimal | None] = mapped_column(_MONEY, nullable=True)
    last_contact_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    next_follow_up_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    disqualify_reason: Mapped[str | None] = mapped_column(nullable=True)
    lost_reason: Mapped[str | None] = mapped_column(nullable=True)
    notes: Mapped[str | None] = mapped_column(nullable=True)
    trello_card_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class LeadStatusChangeModel(Base):
    """`sequence` orders changes made in the same transaction (see `MessageModel`)."""

    __tablename__ = "lead_status_changes"
    __table_args__ = (Index("ix_lead_status_changes_lead_sequence", "lead_id", "sequence"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    lead_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"))
    sequence: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True, nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30), nullable=True)
    to_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(nullable=True)
    changed_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class LeadActivityModel(Base):
    """A lead or a client must be set when the row is written (checked in the
    use case, not by a CHECK constraint, so deleting a client — which nulls
    `client_id` — can never be blocked by its activity history)."""

    __tablename__ = "lead_activities"
    __table_args__ = (
        Index("ix_lead_activities_lead_occurred", "lead_id", "occurred_at"),
        Index("ix_lead_activities_client_id", "client_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=True
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("clients.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    occurred_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ)
    summary: Mapped[str] = mapped_column()
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


# --- GROWTH stage 2: catalog, deals, schedule, payment links, costs ---------
class GrowthServiceModel(Base):
    __tablename__ = "growth_services"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_growth_services_user_code"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(255))
    list_price_net: Mapped[Decimal | None] = mapped_column(_MONEY, nullable=True)
    billing: Mapped[str] = mapped_column(String(20), server_default="one_time")
    default_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class DealModel(Base):
    """`client_id` is NO ACTION (not SET NULL / CASCADE): a client with deals
    can't be deleted by accident; the use case answers 409 first."""

    __tablename__ = "deals"
    __table_args__ = (
        Index("ix_deals_user_status", "user_id", "status"),
        Index("ix_deals_user_closed", "user_id", "closed_at"),
        Index("ix_deals_client_id", "client_id"),
        Index("ix_deals_lead_id", "lead_id"),
        Index("ix_deals_program_id", "program_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("clients.id"))
    lead_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("leads.id", ondelete="SET NULL"), nullable=True
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    program_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("growth_programs.id", ondelete="SET NULL"), nullable=True
    )
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("growth_services.id", ondelete="SET NULL"), nullable=True
    )
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True
    )
    source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    title: Mapped[str] = mapped_column(String(255))
    price_net: Mapped[Decimal] = mapped_column(_MONEY)
    vat_rate: Mapped[Decimal] = mapped_column(Numeric(5, 4), server_default="0.18")
    status: Mapped[str] = mapped_column(String(20), server_default="open")
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    payment_terms: Mapped[str | None] = mapped_column(nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(nullable=True)
    notes: Mapped[str | None] = mapped_column(nullable=True)
    trello_card_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class DealPaymentScheduleModel(Base):
    __tablename__ = "deal_payment_schedule"
    __table_args__ = (Index("ix_deal_payment_schedule_deal_due", "deal_id", "due_date"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"))
    due_date: Mapped[date] = mapped_column(Date)
    amount_net: Mapped[Decimal] = mapped_column(_MONEY)
    description: Mapped[str | None] = mapped_column(nullable=True)


class PaymentLinkModel(Base):
    """A payment entered by hand against a deal: a receipt (collection) or a
    credit. Never deleted; unlinking archives it so history stays."""

    __tablename__ = "payment_links"
    __table_args__ = (
        Index("ix_payment_links_deal_id", "deal_id"),
        Index("ix_payment_links_user_paid", "user_id", "paid_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id"))
    schedule_item_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("deal_payment_schedule.id", ondelete="SET NULL"), nullable=True
    )
    kind: Mapped[str] = mapped_column(String(20))
    source: Mapped[str] = mapped_column(String(20), server_default="manual")
    document_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    amount_gross: Mapped[Decimal] = mapped_column(_MONEY)
    amount_net: Mapped[Decimal] = mapped_column(_MONEY)
    paid_at: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class DealCostModel(Base):
    __tablename__ = "deal_costs"
    __table_args__ = (Index("ix_deal_costs_deal_id", "deal_id"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    deal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(20))
    hours: Mapped[Decimal | None] = mapped_column(Numeric(8, 2), nullable=True)
    hourly_value: Mapped[Decimal | None] = mapped_column(_MONEY, nullable=True)
    amount_net: Mapped[Decimal] = mapped_column(_MONEY)
    description: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class MarketingExpenseModel(Base):
    """A marketing cost of a growth program: a commitment (amount + VAT, due
    on `charge_date`) and what was actually paid. Archived, never deleted."""

    __tablename__ = "marketing_expenses"
    __table_args__ = (
        Index("ix_marketing_expenses_user_program", "user_id", "program_id"),
        Index("ix_marketing_expenses_campaign_id", "campaign_id"),
        Index("ix_marketing_expenses_user_charge", "user_id", "charge_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    program_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("growth_programs.id"))
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("campaigns.id", ondelete="SET NULL"), nullable=True
    )
    expense_type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(nullable=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    amount_net: Mapped[Decimal] = mapped_column(_MONEY)
    vat_amount: Mapped[Decimal] = mapped_column(_MONEY, server_default="0")
    charge_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    paid_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    paid_amount: Mapped[Decimal | None] = mapped_column(_MONEY, nullable=True)
    reference: Mapped[str | None] = mapped_column(nullable=True)
    external_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class GrowthTargetModel(Base):
    """One cell (metric × period) of one version of a program's targets.
    Append-only: a change writes a new version."""

    __tablename__ = "growth_targets"
    __table_args__ = (
        UniqueConstraint(
            "program_id", "version", "metric", "period", name="uq_growth_targets_version_cell"
        ),
        Index("ix_growth_targets_program_version", "program_id", "version"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    program_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("growth_programs.id", ondelete="CASCADE")
    )
    metric: Mapped[str] = mapped_column(String(40))
    period: Mapped[str] = mapped_column(String(20))
    target_value: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    version: Mapped[int] = mapped_column(Integer)
    note: Mapped[str | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())


class GrowthReviewModel(Base):
    """A weekly review. `metrics` is a snapshot frozen when it is finalized."""

    __tablename__ = "growth_reviews"
    __table_args__ = (
        UniqueConstraint("program_id", "week_start", name="uq_growth_reviews_program_week"),
        Index("ix_growth_reviews_user_program", "user_id", "program_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    program_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("growth_programs.id", ondelete="CASCADE")
    )
    week_start: Mapped[date] = mapped_column(Date)
    week_end: Mapped[date] = mapped_column(Date)
    day_index: Mapped[int] = mapped_column(Integer)
    checkpoint: Mapped[str] = mapped_column(String(10), server_default="none")
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict, server_default="{}")
    targets_version: Mapped[int] = mapped_column(Integer, server_default="0")
    conclusions: Mapped[str | None] = mapped_column(nullable=True)
    decisions: Mapped[list[Any]] = mapped_column(JSONB, default=list, server_default="[]")
    status: Mapped[str] = mapped_column(String(10), server_default="draft")
    finalized_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class MarketingPlanSnapshotModel(Base):
    """Latest scheduled-publications snapshot pushed from the content space.

    Singleton row (id=1): each sync replaces the payload, so the marketing
    screen always reads current data without a redeploy.
    """

    __tablename__ = "marketing_plan_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    synced_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class TaskSyncLinkModel(Base):
    """Link between an IDEA OS task and a business-space task.

    idea_os_id is a plain UUID (no FK) so a tombstone row (deleted_at set)
    survives deletion of the task itself.
    """

    __tablename__ = "task_sync_links"
    __table_args__ = (
        Index("ix_task_sync_links_idea_os_id", "idea_os_id"),
        Index("uq_task_sync_links_space_task_id", "space_task_id", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    idea_os_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    space_task_id: Mapped[str] = mapped_column(String(255), nullable=False)
    trello_card_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_synced_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(_TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(_TIMESTAMPTZ, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        _TIMESTAMPTZ, server_default=func.now(), onupdate=func.now()
    )


class SitesRequestNonceModel(Base):
    __tablename__ = "sites_request_nonces"
    __table_args__ = (Index("ix_sites_request_nonces_expires_at", "expires_at"),)

    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    expires_at: Mapped[int] = mapped_column(BigInteger)
