from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.domain.growth_budget import ExpensePaymentStatus, ExpenseType, TargetMetric

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
TargetValue = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class _View(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- expenses ---------------------------------------------------------------
class ExpenseView(_View):
    id: uuid.UUID
    program_id: uuid.UUID
    campaign_id: uuid.UUID | None
    expense_type: ExpenseType
    description: str | None
    period_start: date
    period_end: date
    amount_net: Decimal
    vat_amount: Decimal
    amount_gross: Decimal
    charge_date: date | None
    paid_date: date | None
    paid_amount: Decimal | None
    unpaid_gross: Decimal
    payment_status: ExpensePaymentStatus
    overdue: bool = False
    reference: str | None
    archived_at: datetime | None
    created_at: datetime


class ExpensePageView(BaseModel):
    items: list[ExpenseView]
    total: int
    limit: int
    offset: int


class CreateExpenseRequest(BaseModel):
    program_id: uuid.UUID
    campaign_id: uuid.UUID | None = None
    expense_type: ExpenseType
    description: str | None = Field(default=None, max_length=2000)
    period_start: date
    period_end: date | None = None
    amount_net: Money
    vat_amount: Money | None = None
    """Left out: the program's VAT rate is applied."""
    charge_date: date | None = None
    paid_date: date | None = None
    paid_amount: Money | None = None
    reference: str | None = Field(default=None, max_length=500)


class UpdateExpenseRequest(BaseModel):
    campaign_id: uuid.UUID | None = None
    expense_type: ExpenseType | None = None
    description: str | None = Field(default=None, max_length=2000)
    period_start: date | None = None
    period_end: date | None = None
    amount_net: Money | None = None
    vat_amount: Money | None = None
    charge_date: date | None = None
    paid_date: date | None = None
    paid_amount: Money | None = None
    reference: str | None = Field(default=None, max_length=500)


class ArchiveExpenseRequest(BaseModel):
    archived: bool = True


# --- budget -----------------------------------------------------------------
class BudgetLineView(_View):
    expense_type: ExpenseType
    budget_net: Decimal | None
    accrued_net: Decimal
    utilization: Decimal | None
    over_budget: bool


class BudgetWindowView(_View):
    period: str
    start: date
    end: date
    lines: list[BudgetLineView]
    other_net: Decimal
    total_accrued_net: Decimal
    total_budget_net: Decimal | None
    utilization: Decimal | None
    over_budget: bool


class CampaignBudgetView(_View):
    campaign_id: uuid.UUID
    name: str
    planned_budget_net: Decimal | None
    spent_net: Decimal
    utilization: Decimal | None
    over_budget: bool


class CommitmentsView(BaseModel):
    committed_gross: Decimal
    paid_gross: Decimal
    unpaid_gross: Decimal
    overdue: list[ExpenseView]
    upcoming: list[ExpenseView]
    upcoming_days: int


class BudgetSummaryView(BaseModel):
    program_id: uuid.UUID
    targets_version: int
    windows: list[BudgetWindowView]
    campaigns: list[CampaignBudgetView]
    commitments: CommitmentsView


# --- targets ----------------------------------------------------------------
class TargetCellView(_View):
    metric: TargetMetric
    period: str
    target_value: Decimal | None
    version: int


class CurrentTargetsView(BaseModel):
    version: int
    entries: list[TargetCellView]


class TargetVersionView(BaseModel):
    version: int
    created_at: datetime
    note: str | None
    entries: list[TargetCellView]


class TargetCellRequest(BaseModel):
    metric: TargetMetric
    period: str = Field(..., pattern=r"^(program|month_[1-9][0-9]?)$")
    target_value: TargetValue | None
    """`null` clears the cell in the new version."""


class SetTargetsRequest(BaseModel):
    targets: list[TargetCellRequest] = Field(..., min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
