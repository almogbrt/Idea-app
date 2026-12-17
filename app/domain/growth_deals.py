"""GROWTH module, stage 2: service catalog, deals, payment schedule,
document/payment links and delivery costs.

Green Invoice and the existing cash-flow sheet stay the financial sources of
truth. This layer only records *commitments* (deals, schedules) and *links*
to documents, so collection can be tracked per deal without double counting:

- an invoice is never proof of collection (it is linked as `invoice_ref`);
- a receipt counts once, even if a manual entry recorded it first
  (the manual entry is reconciled and stops counting);
- one external document can be split across deals, but never beyond its
  own amount.

Money is `Decimal`, before VAT ("net") unless the field name says `gross`.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from app.domain.growth import LeadSource

DEFAULT_HOURLY_VALUE = Decimal("250")
_CENTS = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def net_from_gross(gross: Decimal, vat_rate: Decimal) -> Decimal:
    return money(gross / (Decimal(1) + vat_rate))


class ServiceBilling(StrEnum):
    ONE_TIME = "one_time"
    MONTHLY = "monthly"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class DefaultService:
    code: str
    name: str
    list_price_net: Decimal | None
    billing: ServiceBilling
    default_months: int | None = None


DEFAULT_SERVICES: tuple[DefaultService, ...] = (
    DefaultService("business_focus", "Business Focus", Decimal("500"), ServiceBilling.ONE_TIME),
    DefaultService("menu_profit", "Menu Profit", Decimal("3900"), ServiceBilling.ONE_TIME),
    DefaultService("profit_focus", "Profit Focus", Decimal("7500"), ServiceBilling.ONE_TIME),
    DefaultService(
        "cash_flow_control", "Cash Flow Control", Decimal("1800"), ServiceBilling.MONTHLY, 2
    ),
    DefaultService("launch_360", "Launch 360", None, ServiceBilling.CUSTOM),
)
"""The catalog from the GROWTH 60 spec. Loaded on request ("load defaults"),
never seeded by a migration, so production data stays the owner's choice."""


@dataclass(slots=True)
class Service:
    id: uuid.UUID
    user_id: uuid.UUID
    code: str
    name: str
    list_price_net: Decimal | None
    billing: ServiceBilling
    default_months: int | None
    is_active: bool
    created_at: datetime


class DealStatus(StrEnum):
    OPEN = "open"
    WON = "won"
    LOST = "lost"
    CANCELLED = "cancelled"


class PaymentLinkKind(StrEnum):
    RECEIPT = "receipt"
    """Money actually received. The only kind that counts as collection."""
    CREDIT = "credit"
    """A credit note / refund. Reduces the deal's value."""
    INVOICE_REF = "invoice_ref"
    """An invoice, kept for reference. Never counted as collection."""


class PaymentSource(StrEnum):
    GREEN_INVOICE = "green_invoice"
    MANUAL = "manual"


class DealCostKind(StrEnum):
    HOURS = "hours"
    EXPENSE = "expense"


# Green Invoice document types (https://www.greeninvoice.co.il/api-docs).
GI_TAX_INVOICE = 305
GI_INVOICE_RECEIPT = 320
GI_CREDIT_INVOICE = 330
GI_RECEIPT = 400
GI_RECEIPT_TYPES = frozenset({GI_INVOICE_RECEIPT, GI_RECEIPT})


def link_kind_for_document(document_type: int | None) -> PaymentLinkKind:
    """Receipts (and invoice-receipts) are collection, credit notes are
    credits, everything else (tax invoices, unknown types) is a reference
    only — an invoice is not proof that money arrived."""
    if document_type in GI_RECEIPT_TYPES:
        return PaymentLinkKind.RECEIPT
    if document_type == GI_CREDIT_INVOICE:
        return PaymentLinkKind.CREDIT
    return PaymentLinkKind.INVOICE_REF


@dataclass(slots=True)
class Deal:
    id: uuid.UUID
    user_id: uuid.UUID
    client_id: uuid.UUID
    title: str
    price_net: Decimal
    vat_rate: Decimal
    status: DealStatus
    created_at: datetime
    updated_at: datetime
    lead_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    source: LeadSource | None = None
    expected_close_date: date | None = None
    closed_at: datetime | None = None
    payment_terms: str | None = None
    cancelled_at: datetime | None = None
    cancel_reason: str | None = None
    notes: str | None = None
    trello_card_id: str | None = None
    archived_at: datetime | None = None


@dataclass(slots=True)
class PaymentScheduleItem:
    id: uuid.UUID
    deal_id: uuid.UUID
    due_date: date
    amount_net: Decimal
    description: str | None = None


@dataclass(slots=True)
class PaymentLink:
    id: uuid.UUID
    user_id: uuid.UUID
    deal_id: uuid.UUID
    kind: PaymentLinkKind
    source: PaymentSource
    amount_gross: Decimal
    amount_net: Decimal
    paid_at: date
    created_at: datetime
    schedule_item_id: uuid.UUID | None = None
    external_id: str | None = None
    document_type: int | None = None
    document_number: str | None = None
    reference: str | None = None
    reconciled_with_id: uuid.UUID | None = None
    archived_at: datetime | None = None

    @property
    def counts_as_collection(self) -> bool:
        return (
            self.kind == PaymentLinkKind.RECEIPT
            and self.archived_at is None
            and self.reconciled_with_id is None
        )

    @property
    def counts_as_credit(self) -> bool:
        return (
            self.kind == PaymentLinkKind.CREDIT
            and self.archived_at is None
            and self.reconciled_with_id is None
        )


@dataclass(slots=True)
class DealCost:
    id: uuid.UUID
    deal_id: uuid.UUID
    kind: DealCostKind
    amount_net: Decimal
    created_at: datetime
    hours: Decimal | None = None
    hourly_value: Decimal | None = None
    description: str | None = None


@dataclass(slots=True)
class DealTotals:
    """Per-deal money picture. `balance` = (price − credits) − collected.
    Profit only exists once at least one real cost was entered."""

    price_net: Decimal
    credited_net: Decimal
    value_net: Decimal
    collected_net: Decimal
    balance_net: Decimal
    scheduled_net: Decimal
    costs_net: Decimal | None
    profit_net: Decimal | None


def deal_totals(
    deal: Deal,
    links: list[PaymentLink],
    schedule: list[PaymentScheduleItem],
    costs: list[DealCost],
) -> DealTotals:
    credited = sum((link.amount_net for link in links if link.counts_as_credit), Decimal(0))
    collected = sum(
        (link.amount_net for link in links if link.counts_as_collection), Decimal(0)
    )
    value = deal.price_net - credited
    costs_total = sum((c.amount_net for c in costs), Decimal(0)) if costs else None
    return DealTotals(
        price_net=money(deal.price_net),
        credited_net=money(credited),
        value_net=money(value),
        collected_net=money(collected),
        balance_net=money(value - collected),
        scheduled_net=money(sum((s.amount_net for s in schedule), Decimal(0))),
        costs_net=money(costs_total) if costs_total is not None else None,
        profit_net=money(value - costs_total) if costs_total is not None else None,
    )


@dataclass(slots=True)
class DealFilter:
    q: str | None = None
    statuses: list[DealStatus] = field(default_factory=list)
    client_id: uuid.UUID | None = None
    lead_id: uuid.UUID | None = None
    program_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    closed_from: date | None = None
    closed_to: date | None = None
    include_archived: bool = False


@dataclass(slots=True)
class DealWithTotals:
    deal: Deal
    totals: DealTotals


@dataclass(slots=True)
class DealPage:
    items: list[DealWithTotals]
    total: int


@dataclass(slots=True)
class DealDetail:
    deal: Deal
    totals: DealTotals
    schedule: list[PaymentScheduleItem]
    links: list[PaymentLink]
    costs: list[DealCost]


@dataclass(slots=True)
class PaymentCandidate:
    """A Green Invoice document that could be linked to a deal."""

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
    suggested_deal_ids: list[uuid.UUID] = field(default_factory=list)
