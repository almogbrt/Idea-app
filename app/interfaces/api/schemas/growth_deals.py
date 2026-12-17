from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.domain.growth import LeadSource
from app.domain.growth_deals import (
    DealCostKind,
    DealStatus,
    PaymentLinkKind,
    PaymentSource,
    ServiceBilling,
)

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]
VatRate = Annotated[Decimal, Field(ge=0, le=1, max_digits=5, decimal_places=4)]


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- services ---------------------------------------------------------------
class ServiceView(_View):
    id: uuid.UUID
    code: str
    name: str
    list_price_net: Decimal | None
    billing: ServiceBilling
    default_months: int | None
    is_active: bool


class CreateServiceRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_\-]+$")
    name: str = Field(..., min_length=1, max_length=255)
    list_price_net: Money | None = None
    billing: ServiceBilling = ServiceBilling.ONE_TIME
    default_months: int | None = Field(default=None, ge=1, le=60)
    is_active: bool = True


class UpdateServiceRequest(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=64, pattern=r"^[a-z0-9_\-]+$")
    name: str | None = Field(default=None, min_length=1, max_length=255)
    list_price_net: Money | None = None
    billing: ServiceBilling | None = None
    default_months: int | None = Field(default=None, ge=1, le=60)
    is_active: bool | None = None


# --- deals ------------------------------------------------------------------
class DealTotalsView(_View):
    price_net: Decimal
    credited_net: Decimal
    value_net: Decimal
    collected_net: Decimal
    balance_net: Decimal
    scheduled_net: Decimal
    costs_net: Decimal | None
    profit_net: Decimal | None


class DealView(_View):
    id: uuid.UUID
    client_id: uuid.UUID
    lead_id: uuid.UUID | None
    project_id: uuid.UUID | None
    program_id: uuid.UUID | None
    service_id: uuid.UUID | None
    campaign_id: uuid.UUID | None
    source: LeadSource | None
    title: str
    price_net: Decimal
    vat_rate: Decimal
    status: DealStatus
    expected_close_date: date | None
    closed_at: datetime | None
    payment_terms: str | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    notes: str | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DealListItemView(BaseModel):
    deal: DealView
    totals: DealTotalsView


class DealPageView(BaseModel):
    items: list[DealListItemView]
    total: int
    limit: int
    offset: int


class ScheduleItemView(_View):
    id: uuid.UUID
    due_date: date
    amount_net: Decimal
    description: str | None


class PaymentLinkView(_View):
    id: uuid.UUID
    deal_id: uuid.UUID
    kind: PaymentLinkKind
    source: PaymentSource
    external_id: str | None
    document_type: int | None
    document_number: str | None
    amount_gross: Decimal
    amount_net: Decimal
    paid_at: date
    reference: str | None
    schedule_item_id: uuid.UUID | None
    reconciled_with_id: uuid.UUID | None
    archived_at: datetime | None
    counts_as_collection: bool
    counts_as_credit: bool
    created_at: datetime


class DealCostView(_View):
    id: uuid.UUID
    kind: DealCostKind
    hours: Decimal | None
    hourly_value: Decimal | None
    amount_net: Decimal
    description: str | None
    created_at: datetime


class DealDetailView(BaseModel):
    deal: DealView
    totals: DealTotalsView
    schedule: list[ScheduleItemView]
    links: list[PaymentLinkView]
    costs: list[DealCostView]


class CreateDealRequest(BaseModel):
    client_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    source: LeadSource | None = None
    title: str | None = Field(default=None, max_length=255)
    price_net: Money | None = None
    vat_rate: VatRate | None = None
    status: DealStatus = DealStatus.OPEN
    expected_close_date: date | None = None
    closed_at: AwareDatetime | None = None
    payment_terms: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=5000)


class UpdateDealRequest(BaseModel):
    client_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    source: LeadSource | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    price_net: Money | None = None
    vat_rate: VatRate | None = None
    expected_close_date: date | None = None
    closed_at: AwareDatetime | None = None
    payment_terms: str | None = Field(default=None, max_length=2000)
    notes: str | None = Field(default=None, max_length=5000)


class DealStatusRequest(BaseModel):
    status: DealStatus
    closed_at: AwareDatetime | None = None


class CancelDealRequest(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)


class ArchiveDealRequest(BaseModel):
    archived: bool = True


class CreditRequest(BaseModel):
    amount_net: PositiveMoney
    credited_at: date
    reference: str | None = Field(default=None, max_length=500)


class ScheduleItemRequest(BaseModel):
    due_date: date
    amount_net: PositiveMoney
    description: str | None = Field(default=None, max_length=500)


class SetScheduleRequest(BaseModel):
    items: list[ScheduleItemRequest] = Field(default_factory=list, max_length=60)


class CreateCostRequest(BaseModel):
    kind: DealCostKind
    hours: Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=2)] | None = None
    hourly_value: PositiveMoney | None = None
    amount_net: PositiveMoney | None = None
    description: str | None = Field(default=None, max_length=500)


# --- collection -------------------------------------------------------------
class PaymentCandidateView(_View):
    external_id: str
    document_type: int | None
    document_number: str | None
    kind: PaymentLinkKind
    date: str
    amount_gross: Decimal
    allocated_gross: Decimal
    remaining_gross: Decimal
    client_name: str | None
    description: str | None
    matched_client_id: uuid.UUID | None
    suggested_deal_ids: list[uuid.UUID]


class LinkDocumentRequest(BaseModel):
    deal_id: uuid.UUID
    external_id: str = Field(..., min_length=1, max_length=128)
    document_date: date
    amount_gross: PositiveMoney | None = None
    amount_net: PositiveMoney | None = None
    schedule_item_id: uuid.UUID | None = None


class ManualPaymentRequest(BaseModel):
    deal_id: uuid.UUID
    amount_gross: PositiveMoney
    amount_net: PositiveMoney | None = None
    paid_at: date
    reference: str | None = Field(default=None, max_length=500)
    schedule_item_id: uuid.UUID | None = None


class ReconcileRequest(BaseModel):
    with_link_id: uuid.UUID


class OpenBalancesView(BaseModel):
    items: list[DealListItemView]
    total_value_net: Decimal
    total_collected_net: Decimal
    total_balance_net: Decimal
