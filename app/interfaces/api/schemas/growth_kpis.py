from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.domain.growth_budget import TargetMetric
from app.domain.growth_kpi import Checkpoint, ReviewStatus


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class KpiValueView(_View):
    value: Decimal | None
    note: str | None


class KpisView(_View):
    start: date
    end: date
    leads: int
    leads_paid: int
    leads_organic: int
    relevant_leads: int
    relevant_paid: int
    conversations: int
    deals_won: int
    new_clients: int
    deal_value_net: Decimal
    deal_value_paid_net: Decimal
    collected_net: Decimal
    media_spend_net: Decimal
    management_spend_net: Decimal
    marketing_spend_net: Decimal
    marketing_paid_net: Decimal
    cash_after_marketing_net: Decimal
    cpl: KpiValueView
    qualified_cpl: KpiValueView
    cac: KpiValueView
    cost_per_deal: KpiValueView
    relevance_rate: KpiValueView
    conversion_rate: KpiValueView
    roas: KpiValueView
    value_to_investment: KpiValueView
    lead_quality: dict[str, int]


class AttainmentView(_View):
    metric: TargetMetric
    actual: Decimal
    target: Decimal
    ratio: Decimal
    lower_is_better: bool


class OpenPositionView(_View):
    open_deals: int
    open_deals_value_net: Decimal
    collection_balance_net: Decimal
    expected_collection_net: Decimal


class DashboardView(_View):
    program_id: uuid.UUID
    period: str | None
    start: date
    end: date
    days_elapsed: int
    days_remaining: int
    targets_version: int
    kpis: KpisView
    attainment: list[AttainmentView]
    position: OpenPositionView


class WeekRowView(_View):
    week: int
    start: date
    end: date
    leads: int
    relevant_leads: int
    deals_won: int
    deal_value_net: Decimal
    collected_net: Decimal
    media_spend_net: Decimal


class CumulativePointView(_View):
    day: date
    deal_value_net: Decimal
    collected_net: Decimal
    deal_value_target: Decimal | None
    collected_target: Decimal | None


class ChartsView(_View):
    weekly: list[WeekRowView]
    cumulative: list[CumulativePointView]


class DecisionModel(_View):
    decision: str = Field(..., min_length=1, max_length=1000)
    owner: str | None = Field(default=None, max_length=200)
    due_date: date | None = None


class ReviewView(_View):
    id: uuid.UUID
    program_id: uuid.UUID
    week_start: date
    week_end: date
    day_index: int
    checkpoint: Checkpoint
    metrics: dict[str, Any]
    targets_version: int
    status: ReviewStatus
    conclusions: str | None
    decisions: list[DecisionModel]
    finalized_at: datetime | None
    created_at: datetime
    updated_at: datetime


class CreateReviewRequest(BaseModel):
    week_of: date | None = None


class UpdateReviewRequest(BaseModel):
    conclusions: str | None = Field(default=None, max_length=10000)
    decisions: list[DecisionModel] | None = Field(default=None, max_length=50)


class AlertSettingsView(BaseModel):
    untreated_lead_hours: int
    upcoming_commitment_days: int
    target_gap_ratio: Decimal


class AlertSettingsRequest(BaseModel):
    untreated_lead_hours: int | None = Field(default=None, ge=1, le=720)
    upcoming_commitment_days: int | None = Field(default=None, ge=0, le=90)
    target_gap_ratio: Decimal | None = Field(default=None, ge=0, lt=1, decimal_places=2)
