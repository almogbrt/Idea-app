"""GROWTH module, stage 3: marketing expenses, budgets and versioned targets.

No value is hard-coded here: every budget and target comes from
`growth_targets`, which Almog edits. A change writes a new version and the
current value of a cell (metric × period) is the one in its latest version,
so the full history stays.

An expense is both a commitment (amount + VAT, charged on `charge_date`) and
a payment (`paid_amount`, gross, on `paid_date`); they are shown apart. Budget
use is measured on the accrued net amount, spread by day over the expense's
service period, so a monthly fee lands in the month it covers.

Money is `Decimal`, before VAT ("net") unless the field name says otherwise.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from app.domain.growth import GrowthProgram
from app.domain.growth_deals import money

MONTH_DAYS = 30
"""Program "months" are 30-day blocks from the start date, as in the spec
(day 30 checkpoint, "month 2 ongoing 30")."""

PROGRAM_PERIOD = "program"
_MONTH_PERIOD = re.compile(r"^month_([1-9][0-9]?)$")
_RATIO = Decimal("0.0001")


class ExpenseType(StrEnum):
    MEDIA = "media"
    MANAGEMENT = "management"
    CREATIVE = "creative"
    TOOLS = "tools"
    OTHER = "other"


class ExpensePaymentStatus(StrEnum):
    UNPAID = "unpaid"
    PARTIAL = "partial"
    PAID = "paid"


class TargetMetric(StrEnum):
    LEADS = "leads"
    RELEVANT_LEADS = "relevant_leads"
    CONVERSATIONS = "conversations"
    """Calls or meetings held."""
    DEALS_WON = "deals_won"
    DEAL_VALUE_NET = "deal_value_net"
    COLLECTED_NET = "collected_net"
    CPL_NET = "cpl_net"
    """A ceiling: lower is better."""
    BUDGET_MEDIA_NET = "budget_media_net"
    BUDGET_MANAGEMENT_NET = "budget_management_net"


BUDGET_METRICS: dict[ExpenseType, TargetMetric] = {
    ExpenseType.MEDIA: TargetMetric.BUDGET_MEDIA_NET,
    ExpenseType.MANAGEMENT: TargetMetric.BUDGET_MANAGEMENT_NET,
}


@dataclass(slots=True)
class MarketingExpense:
    id: uuid.UUID
    user_id: uuid.UUID
    program_id: uuid.UUID
    expense_type: ExpenseType
    period_start: date
    period_end: date
    amount_net: Decimal
    vat_amount: Decimal
    created_at: datetime
    updated_at: datetime
    campaign_id: uuid.UUID | None = None
    description: str | None = None
    charge_date: date | None = None
    paid_date: date | None = None
    paid_amount: Decimal | None = None
    reference: str | None = None
    external_ref: str | None = None
    archived_at: datetime | None = None

    @property
    def amount_gross(self) -> Decimal:
        return self.amount_net + self.vat_amount

    @property
    def paid_gross(self) -> Decimal:
        return self.paid_amount or Decimal(0)

    @property
    def unpaid_gross(self) -> Decimal:
        return max(self.amount_gross - self.paid_gross, Decimal(0))

    @property
    def payment_status(self) -> ExpensePaymentStatus:
        if self.paid_gross <= 0:
            return ExpensePaymentStatus.UNPAID
        if self.paid_gross < self.amount_gross:
            return ExpensePaymentStatus.PARTIAL
        return ExpensePaymentStatus.PAID

    def is_overdue(self, today: date) -> bool:
        return (
            self.charge_date is not None
            and self.charge_date < today
            and self.payment_status is not ExpensePaymentStatus.PAID
        )


@dataclass(slots=True)
class ExpenseFilter:
    program_id: uuid.UUID | None = None
    campaign_id: uuid.UUID | None = None
    expense_type: ExpenseType | None = None
    payment_status: ExpensePaymentStatus | None = None
    include_archived: bool = False


@dataclass(slots=True)
class ExpensePage:
    items: list[MarketingExpense]
    total: int


@dataclass(slots=True)
class TargetEntry:
    id: uuid.UUID
    program_id: uuid.UUID
    metric: TargetMetric
    period: str
    target_value: Decimal | None
    """`None` in a version clears that cell."""
    version: int
    created_at: datetime
    note: str | None = None


@dataclass(slots=True)
class TargetVersion:
    version: int
    created_at: datetime
    note: str | None
    entries: list[TargetEntry]


@dataclass(slots=True)
class CurrentTargets:
    version: int
    """Latest version number; 0 when no target was ever set."""
    entries: list[TargetEntry]
    """The current value of every cell that has one."""

    def value(self, metric: TargetMetric, period: str) -> Decimal | None:
        for e in self.entries:
            if e.metric is metric and e.period == period:
                return e.target_value
        return None


@dataclass(slots=True)
class ProgramWindow:
    period: str
    start: date
    end: date
    """Inclusive."""


@dataclass(slots=True)
class BudgetLine:
    expense_type: ExpenseType
    budget_net: Decimal | None
    accrued_net: Decimal
    utilization: Decimal | None
    """accrued / budget; `None` when there is no budget to compare to."""
    over_budget: bool


@dataclass(slots=True)
class BudgetWindow:
    period: str
    start: date
    end: date
    lines: list[BudgetLine]
    other_net: Decimal
    """Creative, tools and other: counted in the total, no budget of their own."""
    total_accrued_net: Decimal
    total_budget_net: Decimal | None
    utilization: Decimal | None
    over_budget: bool


@dataclass(slots=True)
class CampaignBudget:
    campaign_id: uuid.UUID
    name: str
    planned_budget_net: Decimal | None
    spent_net: Decimal
    utilization: Decimal | None
    over_budget: bool


@dataclass(slots=True)
class Commitments:
    committed_gross: Decimal
    paid_gross: Decimal
    unpaid_gross: Decimal
    overdue: list[MarketingExpense]
    upcoming: list[MarketingExpense]
    """Unpaid, charged within the next `upcoming_days` days (today included)."""
    upcoming_days: int


@dataclass(slots=True)
class BudgetSummary:
    program_id: uuid.UUID
    targets_version: int
    windows: list[BudgetWindow]
    campaigns: list[CampaignBudget]
    commitments: Commitments


# --- periods ----------------------------------------------------------------
def month_count(program: GrowthProgram) -> int:
    return max(1, -(-program.duration_days // MONTH_DAYS))


def program_windows(program: GrowthProgram) -> list[ProgramWindow]:
    """The whole program, then each 30-day month (the last one clipped)."""
    windows = [ProgramWindow(PROGRAM_PERIOD, program.start_date, program.end_date)]
    for n in range(1, month_count(program) + 1):
        start = program.start_date + timedelta(days=(n - 1) * MONTH_DAYS)
        end = min(start + timedelta(days=MONTH_DAYS - 1), program.end_date)
        windows.append(ProgramWindow(f"month_{n}", start, end))
    return windows


def is_valid_period(period: str, program: GrowthProgram) -> bool:
    if period == PROGRAM_PERIOD:
        return True
    match = _MONTH_PERIOD.match(period)
    return match is not None and int(match.group(1)) <= month_count(program)


# --- calculations -----------------------------------------------------------
def ratio(part: Decimal, whole: Decimal | None) -> Decimal | None:
    if whole is None or whole <= 0:
        return None
    return (part / whole).quantize(_RATIO, rounding=ROUND_HALF_UP)


def accrued_in_window(expense: MarketingExpense, start: date, end: date) -> Decimal:
    """The part of the expense's net amount that falls in [start, end], spread
    evenly over the days of its service period."""
    days = (expense.period_end - expense.period_start).days + 1
    if days <= 0:
        return Decimal(0)
    overlap_start = max(start, expense.period_start)
    overlap_end = min(end, expense.period_end)
    overlap = (overlap_end - overlap_start).days + 1
    if overlap <= 0:
        return Decimal(0)
    if overlap >= days:
        return expense.amount_net
    return money(expense.amount_net * overlap / days)


def current_targets(entries: list[TargetEntry]) -> CurrentTargets:
    latest: dict[tuple[TargetMetric, str], TargetEntry] = {}
    for entry in sorted(entries, key=lambda e: e.version):
        latest[(entry.metric, entry.period)] = entry
    return CurrentTargets(
        version=max((e.version for e in entries), default=0),
        entries=[e for e in latest.values() if e.target_value is not None],
    )


def target_history(entries: list[TargetEntry]) -> list[TargetVersion]:
    """Newest version first."""
    by_version: dict[int, list[TargetEntry]] = {}
    for entry in entries:
        by_version.setdefault(entry.version, []).append(entry)
    return [
        TargetVersion(
            version=v,
            created_at=min(e.created_at for e in rows),
            note=next((e.note for e in rows if e.note), None),
            entries=rows,
        )
        for v, rows in sorted(by_version.items(), reverse=True)
    ]


def budget_window(
    window: ProgramWindow, expenses: list[MarketingExpense], targets: CurrentTargets
) -> BudgetWindow:
    accrued: dict[ExpenseType, Decimal] = {t: Decimal(0) for t in ExpenseType}
    for expense in expenses:
        if expense.archived_at is None:
            accrued[expense.expense_type] += accrued_in_window(expense, window.start, window.end)

    lines = []
    for expense_type, metric in BUDGET_METRICS.items():
        budget = targets.value(metric, window.period)
        if budget is None and window.period == PROGRAM_PERIOD:
            budget = _sum_of_months(targets, metric)
        spent = money(accrued[expense_type])
        lines.append(
            BudgetLine(
                expense_type=expense_type,
                budget_net=budget,
                accrued_net=spent,
                utilization=ratio(spent, budget),
                over_budget=budget is not None and spent > budget,
            )
        )

    other = money(sum((v for t, v in accrued.items() if t not in BUDGET_METRICS), Decimal(0)))
    total = money(sum(accrued.values(), Decimal(0)))
    budgets = [line.budget_net for line in lines if line.budget_net is not None]
    total_budget = money(sum(budgets, Decimal(0))) if budgets else None
    return BudgetWindow(
        period=window.period,
        start=window.start,
        end=window.end,
        lines=lines,
        other_net=other,
        total_accrued_net=total,
        total_budget_net=total_budget,
        utilization=ratio(total, total_budget),
        over_budget=any(line.over_budget for line in lines),
    )


def _sum_of_months(targets: CurrentTargets, metric: TargetMetric) -> Decimal | None:
    """A program with only monthly budgets has their sum as its budget."""
    months = [
        e.target_value
        for e in targets.entries
        if e.metric is metric and e.target_value is not None and _MONTH_PERIOD.match(e.period)
    ]
    return money(sum(months, Decimal(0))) if months else None


def commitments(expenses: list[MarketingExpense], today: date, upcoming_days: int) -> Commitments:
    live = [e for e in expenses if e.archived_at is None]
    horizon = today + timedelta(days=upcoming_days)
    upcoming = [
        e
        for e in live
        if e.charge_date is not None
        and today <= e.charge_date <= horizon
        and e.payment_status is not ExpensePaymentStatus.PAID
    ]
    return Commitments(
        committed_gross=money(sum((e.amount_gross for e in live), Decimal(0))),
        paid_gross=money(sum((e.paid_gross for e in live), Decimal(0))),
        unpaid_gross=money(sum((e.unpaid_gross for e in live), Decimal(0))),
        overdue=sorted(
            (e for e in live if e.is_overdue(today)), key=lambda e: e.charge_date or today
        ),
        upcoming=sorted(upcoming, key=lambda e: e.charge_date or today),
        upcoming_days=upcoming_days,
    )
