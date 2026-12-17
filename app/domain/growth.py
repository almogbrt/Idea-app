"""GROWTH module domain: growth programs, campaigns, leads and their history.

Kept apart from `entities.py` so the growth module stays self-contained.
Same rules as the rest of the domain layer: plain dataclasses, no framework
or infrastructure imports. Money is `Decimal` (never float) and always
before VAT ("net") unless a field name says otherwise.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum

DEFAULT_PROGRAM_DURATION_DAYS = 60
DEFAULT_VAT_RATE = Decimal("0.18")


class ProgramStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class CampaignChannel(StrEnum):
    META = "meta"
    GOOGLE = "google"
    INSTAGRAM_ORGANIC = "instagram_organic"
    FACEBOOK_ORGANIC = "facebook_organic"
    WHATSAPP = "whatsapp"
    REFERRAL = "referral"
    OTHER = "other"


class CampaignStatus(StrEnum):
    PLANNED = "planned"
    ACTIVE = "active"
    PAUSED = "paused"
    ENDED = "ended"


class LeadStatus(StrEnum):
    NEW = "new"
    CONTACTED = "contacted"
    RELEVANT = "relevant"
    MEETING_SCHEDULED = "meeting_scheduled"
    MEETING_HELD = "meeting_held"
    PROPOSAL_SENT = "proposal_sent"
    NEGOTIATION = "negotiation"
    WON = "won"
    LOST = "lost"
    NOT_RELEVANT = "not_relevant"


FUNNEL_ORDER: tuple[LeadStatus, ...] = (
    LeadStatus.NEW,
    LeadStatus.CONTACTED,
    LeadStatus.RELEVANT,
    LeadStatus.MEETING_SCHEDULED,
    LeadStatus.MEETING_HELD,
    LeadStatus.PROPOSAL_SENT,
    LeadStatus.NEGOTIATION,
    LeadStatus.WON,
)
"""The forward path of the funnel. LOST and NOT_RELEVANT are exits, not stages."""

RELEVANT_STAGES: frozenset[LeadStatus] = frozenset(
    FUNNEL_ORDER[FUNNEL_ORDER.index(LeadStatus.RELEVANT) :]
)
"""A lead counts as relevant once it has ever reached any of these statuses —
so it stays counted after it moves on, or is later lost."""


class LeadQuality(StrEnum):
    """Kept separate from status, so the assessment isn't lost as the lead moves."""

    UNKNOWN = "unknown"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class LeadSource(StrEnum):
    PAID = "paid"
    ORGANIC = "organic"
    REFERRAL = "referral"
    DIRECT = "direct"
    OTHER = "other"


class LeadActivityKind(StrEnum):
    CALL = "call"
    MESSAGE = "message"
    MEETING = "meeting"
    PROPOSAL = "proposal"
    NOTE = "note"


CONTACT_ACTIVITY_KINDS: frozenset[LeadActivityKind] = frozenset(
    {
        LeadActivityKind.CALL,
        LeadActivityKind.MESSAGE,
        LeadActivityKind.MEETING,
        LeadActivityKind.PROPOSAL,
    }
)
"""Activities that are real contact with the lead and so move `last_contact_at`.
An internal note does not."""


@dataclass(slots=True)
class GrowthProgram:
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    start_date: date
    duration_days: int
    status: ProgramStatus
    vat_rate: Decimal
    settings: dict[str, object]
    notes: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def end_date(self) -> date:
        """Inclusive last day of the program."""
        return self.start_date + timedelta(days=self.duration_days - 1)


@dataclass(slots=True)
class Campaign:
    id: uuid.UUID
    user_id: uuid.UUID
    program_id: uuid.UUID | None
    name: str
    channel: CampaignChannel
    is_paid: bool
    status: CampaignStatus
    start_date: date | None
    end_date: date | None
    planned_budget_net: Decimal | None
    external_ref: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(slots=True)
class Lead:
    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    status: LeadStatus
    quality: LeadQuality
    source: LeadSource
    received_at: datetime
    created_at: datetime
    updated_at: datetime
    program_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None
    duplicate_of_id: uuid.UUID | None = None
    business_name: str | None = None
    phone_raw: str | None = None
    phone_normalized: str | None = None
    email: str | None = None
    channel: str | None = None
    ad_name: str | None = None
    service_interest: str | None = None
    potential_value_net: Decimal | None = None
    last_contact_at: datetime | None = None
    next_follow_up_at: datetime | None = None
    disqualify_reason: str | None = None
    lost_reason: str | None = None
    notes: str | None = None
    trello_card_id: str | None = None
    archived_at: datetime | None = None


@dataclass(slots=True)
class LeadStatusChange:
    id: uuid.UUID
    lead_id: uuid.UUID
    from_status: LeadStatus | None
    to_status: LeadStatus
    changed_at: datetime
    note: str | None = None


@dataclass(slots=True)
class LeadActivity:
    id: uuid.UUID
    user_id: uuid.UUID
    kind: LeadActivityKind
    occurred_at: datetime
    summary: str
    created_at: datetime
    lead_id: uuid.UUID | None = None
    client_id: uuid.UUID | None = None


@dataclass(slots=True)
class LeadFilter:
    """Everything the leads list can be narrowed by. `None` means "don't filter"."""

    q: str | None = None
    statuses: list[LeadStatus] = field(default_factory=list)
    quality: LeadQuality | None = None
    source: LeadSource | None = None
    campaign_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None
    follow_up_due_before: datetime | None = None
    received_from: datetime | None = None
    received_to: datetime | None = None
    include_archived: bool = False
    unique_only: bool = False
    """Leave out leads marked as a duplicate of another lead."""


@dataclass(slots=True)
class LeadPage:
    items: list[Lead]
    total: int


@dataclass(slots=True)
class DuplicateCandidates:
    """Possible duplicates of a lead, by phone or email. Shown, never merged."""

    leads: list[Lead]
    clients: list[ClientMatch]


@dataclass(slots=True)
class ClientMatch:
    client_id: uuid.UUID
    name: str
    matched_on: str
    """"phone" or "email"."""


@dataclass(slots=True)
class FunnelStage:
    status: LeadStatus
    current: int
    """Leads whose status is this one right now."""
    reached: int
    """Leads that have ever been at this stage or further along the funnel."""


@dataclass(slots=True)
class Funnel:
    total: int
    stages: list[FunnelStage]
    lost: int
    not_relevant: int


_NON_DIGITS = re.compile(r"\D")


def normalize_phone(raw: str | None) -> str | None:
    """Best-effort E.164 for phone numbers typed by hand, Israel-first.

    "050-123 4567", "+972 50 1234567", "972501234567" and "00972501234567"
    all become "+972501234567". Returns `None` for anything too short to be a
    phone number, so a typo never becomes a false duplicate match.
    """
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return None
    digits = _NON_DIGITS.sub("", stripped)
    if len(digits) < 7:
        return None
    if stripped.startswith("+"):
        return f"+{digits}"
    if digits.startswith("00"):
        return f"+{digits[2:]}"
    if digits.startswith("972") and len(digits) >= 11:
        return f"+{digits}"
    if digits.startswith("0") and len(digits) in (9, 10):
        return f"+972{digits[1:]}"
    return f"+{digits}"


def normalize_email(raw: str | None) -> str | None:
    if raw is None:
        return None
    email = raw.strip().lower()
    return email or None
