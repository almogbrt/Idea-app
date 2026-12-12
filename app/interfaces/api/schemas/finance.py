from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field


class IncomeRecordView(BaseModel):
    id: str
    date: str
    amount: float
    currency: str
    client_name: str | None
    description: str | None
    status: str
    green_invoice_client_id: str | None
    matched_client_id: uuid.UUID | None


class ExpenseRecordView(BaseModel):
    id: str
    date: str
    amount: float
    currency: str
    category: str | None
    description: str | None


class FinanceOverviewView(BaseModel):
    from_date: date
    to_date: date
    income: list[IncomeRecordView]
    expenses: list[ExpenseRecordView]
    total_income: float
    total_expenses: float
    net: float


class CashFlowSnapshotView(BaseModel):
    current_balance: float
    fixed_expenses_this_month: float
    dues_this_month: float
    projected_end_of_month_balance: float
    fetched_at: datetime


class CashFlowForecastMonthView(BaseModel):
    month: str
    opening_balance: float | None
    total_receipts: float | None
    total_payments: float | None
    net_flow: float | None
    projected_balance: float | None
    breakeven_income: float | None
    credit_margin: float | None
    collections: float | None
    owner_draw: float | None = None


class CashFlowHighlightView(BaseModel):
    label: str
    value: str


class CashFlowForecastView(BaseModel):
    title: str
    months: list[CashFlowForecastMonthView]
    highlights: list[CashFlowHighlightView]
    first_negative_month: str | None
    lowest_balance_month: str | None
    lowest_balance: float | None
    fetched_at: datetime
    sheet_url: str = ""
    stale: bool = False


class DailyCashFlowEventView(BaseModel):
    day: date
    description: str
    amount: float
    kind: str


class DailyCashFlowDayView(BaseModel):
    day: date
    inflow: float
    outflow: float
    closing_balance: float
    events: list[DailyCashFlowEventView]


class DailyCashFlowView(BaseModel):
    opening_balance: float
    balance_date: date
    balance_entered: bool
    days: list[DailyCashFlowDayView]
    overdue: list[DailyCashFlowEventView]
    overdue_total: float
    expected_income: float
    first_negative_day: date | None
    lowest_balance: float | None
    lowest_balance_day: date | None
    fetched_at: datetime
    sheet_url: str = ""
    stale: bool = False


class LinkIncomeClientRequest(BaseModel):
    green_invoice_client_id: str = Field(..., min_length=1)
    green_invoice_client_name: str = Field(..., min_length=1)
    client_id: uuid.UUID
