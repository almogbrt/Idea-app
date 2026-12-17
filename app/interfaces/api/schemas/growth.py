from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, Field

from app.domain.entities import ProjectType
from app.domain.growth import (
    CampaignChannel,
    CampaignStatus,
    LeadActivityKind,
    LeadQuality,
    LeadSource,
    LeadStatus,
    ProgramStatus,
)

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
_EMAIL_PATTERN = r"^$|^[^@\s]+@[^@\s]+\.[^@\s]+$"


# --- programs ---------------------------------------------------------------
class ProgramView(BaseModel):
    id: uuid.UUID
    name: str
    start_date: date
    end_date: date
    duration_days: int
    status: ProgramStatus
    vat_rate: Decimal
    notes: str | None
    created_at: datetime
    updated_at: datetime


class CreateProgramRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    start_date: date
    duration_days: int = Field(default=60, ge=1, le=730)
    vat_rate: Decimal = Field(default=Decimal("0.18"), ge=0, le=1, decimal_places=4)
    status: ProgramStatus = ProgramStatus.DRAFT
    notes: str | None = Field(default=None, max_length=5000)


class UpdateProgramRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    start_date: date | None = None
    duration_days: int | None = Field(default=None, ge=1, le=730)
    vat_rate: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=4)
    status: ProgramStatus | None = None
    notes: str | None = Field(default=None, max_length=5000)


# --- campaigns --------------------------------------------------------------
class CampaignView(BaseModel):
    id: uuid.UUID
    program_id: uuid.UUID | None
    name: str
    channel: CampaignChannel
    is_paid: bool
    status: CampaignStatus
    start_date: date | None
    end_date: date | None
    planned_budget_net: Decimal | None
    archived: bool
    created_at: datetime


class CreateCampaignRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    channel: CampaignChannel
    is_paid: bool = False
    program_id: uuid.UUID | None = None
    status: CampaignStatus = CampaignStatus.PLANNED
    start_date: date | None = None
    end_date: date | None = None
    planned_budget_net: Money | None = None


class UpdateCampaignRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    channel: CampaignChannel | None = None
    is_paid: bool | None = None
    program_id: uuid.UUID | None = None
    status: CampaignStatus | None = None
    start_date: date | None = None
    end_date: date | None = None
    planned_budget_net: Money | None = None
    archived: bool | None = None


# --- leads ------------------------------------------------------------------
class LeadView(BaseModel):
    id: uuid.UUID
    name: str
    business_name: str | None
    phone: str | None
    phone_normalized: str | None
    email: str | None
    received_at: datetime
    source: LeadSource
    channel: str | None
    program_id: uuid.UUID | None
    campaign_id: uuid.UUID | None
    ad_name: str | None
    service_interest: str | None
    quality: LeadQuality
    status: LeadStatus
    potential_value_net: Decimal | None
    last_contact_at: datetime | None
    next_follow_up_at: datetime | None
    disqualify_reason: str | None
    lost_reason: str | None
    notes: str | None
    client_id: uuid.UUID | None
    duplicate_of_id: uuid.UUID | None
    trello_card_id: str | None
    archived: bool
    created_at: datetime
    updated_at: datetime


class LeadPageView(BaseModel):
    items: list[LeadView]
    total: int
    limit: int
    offset: int


class ClientMatchView(BaseModel):
    client_id: uuid.UUID
    name: str
    matched_on: str


class DuplicatesView(BaseModel):
    leads: list[LeadView]
    clients: list[ClientMatchView]


class StatusChangeView(BaseModel):
    id: uuid.UUID
    from_status: LeadStatus | None
    to_status: LeadStatus
    changed_at: datetime
    note: str | None


class ActivityView(BaseModel):
    id: uuid.UUID
    kind: LeadActivityKind
    occurred_at: datetime
    summary: str
    created_at: datetime


class LeadDetailView(BaseModel):
    lead: LeadView
    status_changes: list[StatusChangeView]
    activities: list[ActivityView]
    duplicates: DuplicatesView


class CreatedLeadView(BaseModel):
    lead: LeadView
    duplicates: DuplicatesView


class _LeadFields(BaseModel):
    business_name: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=50)
    email: str | None = Field(default=None, max_length=320, pattern=_EMAIL_PATTERN)
    channel: str | None = Field(default=None, max_length=50)
    program_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    ad_name: str | None = Field(default=None, max_length=255)
    service_interest: str | None = Field(default=None, max_length=255)
    potential_value_net: Money | None = None
    next_follow_up_at: AwareDatetime | None = None
    notes: str | None = Field(default=None, max_length=10000)


class CreateLeadRequest(_LeadFields):
    name: str = Field(..., min_length=1, max_length=255)
    source: LeadSource
    quality: LeadQuality = LeadQuality.UNKNOWN
    status: LeadStatus = LeadStatus.NEW
    received_at: AwareDatetime | None = None
    client_id: uuid.UUID | None = None
    lost_reason: str | None = Field(default=None, max_length=2000)
    disqualify_reason: str | None = Field(default=None, max_length=2000)


class UpdateLeadRequest(_LeadFields):
    """Partial update: only the fields sent are changed; send `null` to clear one."""

    name: str | None = Field(default=None, min_length=1, max_length=255)
    source: LeadSource | None = None
    quality: LeadQuality | None = None
    received_at: AwareDatetime | None = None
    lost_reason: str | None = Field(default=None, max_length=2000)
    disqualify_reason: str | None = Field(default=None, max_length=2000)


class ChangeStatusRequest(BaseModel):
    status: LeadStatus
    note: str | None = Field(default=None, max_length=2000)
    reason: str | None = Field(default=None, max_length=2000)
    """Required when moving to `lost` or `not_relevant` (unless already on the lead)."""


class ArchiveRequest(BaseModel):
    archived: bool = True


class MarkDuplicateRequest(BaseModel):
    duplicate_of_id: uuid.UUID | None


class LinkClientRequest(BaseModel):
    client_id: uuid.UUID | None


class ConvertLeadRequest(BaseModel):
    client_id: uuid.UUID | None = None
    """Existing client to link to. Empty: the lead's linked client, or a new one."""
    create_project: bool = False
    project_name: str | None = Field(default=None, min_length=1, max_length=255)
    project_type: ProjectType = ProjectType.CONSULTING


class ConversionView(BaseModel):
    lead: LeadView
    client_id: uuid.UUID
    client_name: str
    client_created: bool
    project_id: uuid.UUID | None


class CreateActivityRequest(BaseModel):
    kind: LeadActivityKind
    summary: str = Field(..., min_length=1, max_length=10000)
    occurred_at: AwareDatetime | None = None
    next_follow_up_at: AwareDatetime | None = None
    """Sets the lead's next follow-up in the same step (only when sent)."""


class FunnelStageView(BaseModel):
    status: LeadStatus
    current: int
    reached: int


class FunnelView(BaseModel):
    total: int
    stages: list[FunnelStageView]
    lost: int
    not_relevant: int
