"""GROWTH module, stage 4: KPI formulas, chart series and weekly review
snapshots.

Pure functions over plain "facts" the use case gathers, so each formula is
tested against known numbers. Rules from the plan:

* every amount is before VAT, `Decimal`, ILS;
* a zero denominator or missing input gives `None` with a Hebrew reason,
  never a misleading 0;
* paid (media-attributed) and organic leads are counted apart;
* signed deal value is not accounting income, and "cash after marketing"
  is never called profit.
"""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any

from app.domain.growth import GrowthProgram, LeadQuality
from app.domain.growth_budget import (
    PROGRAM_PERIOD,
    CurrentTargets,
    ExpenseType,
    MarketingExpense,
    ProgramWindow,
    TargetMetric,
    accrued_in_window,
)
from app.domain.growth_deals import money

WEEK_DAYS = 7
CHECKPOINT_DAYS = (14, 30, 60)
_RATIO = Decimal("0.0001")


class Checkpoint(StrEnum):
    NONE = "none"
    DAY_14 = "14"
    DAY_30 = "30"
    DAY_60 = "60"


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    FINAL = "final"


# --- facts --------------------------------------------------------------------
@dataclass(slots=True)
class LeadFact:
    id: uuid.UUID
    received_on: date
    paid: bool
    """Attributed to media: source is paid, or its campaign is a paid one."""
    relevant: bool
    """Ever reached "relevant" or a later stage."""
    won: bool
    """Has at least one won deal."""
    quality: LeadQuality = LeadQuality.UNKNOWN


@dataclass(slots=True)
class DealFact:
    id: uuid.UUID
    client_id: uuid.UUID
    closed_on: date
    value_net: Decimal
    """Price after credits."""
    paid: bool
    first_for_client: bool
    """The client's first won deal ever, so it makes a new client."""


@dataclass(slots=True)
class CollectionFact:
    paid_on: date
    amount_net: Decimal


@dataclass(slots=True)
class Facts:
    leads: list[LeadFact] = field(default_factory=list)
    deals: list[DealFact] = field(default_factory=list)
    collections: list[CollectionFact] = field(default_factory=list)
    conversations: list[date] = field(default_factory=list)
    """Dates of calls and meetings with the program's leads."""
    expenses: list[MarketingExpense] = field(default_factory=list)


# --- results ------------------------------------------------------------------
@dataclass(slots=True)
class KpiValue:
    value: Decimal | None
    note: str | None = None
    """Why the value is missing, when it is."""


@dataclass(slots=True)
class Attainment:
    metric: TargetMetric
    actual: Decimal
    target: Decimal
    ratio: Decimal
    lower_is_better: bool = False


@dataclass(slots=True)
class Kpis:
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
    cpl: KpiValue
    qualified_cpl: KpiValue
    cac: KpiValue
    cost_per_deal: KpiValue
    relevance_rate: KpiValue
    conversion_rate: KpiValue
    roas: KpiValue
    value_to_investment: KpiValue
    lead_quality: dict[str, int]


@dataclass(slots=True)
class WeekRow:
    week: int
    start: date
    end: date
    leads: int
    relevant_leads: int
    deals_won: int
    deal_value_net: Decimal
    collected_net: Decimal
    media_spend_net: Decimal


@dataclass(slots=True)
class CumulativePoint:
    day: date
    deal_value_net: Decimal
    collected_net: Decimal
    deal_value_target: Decimal | None
    collected_target: Decimal | None


# --- helpers ------------------------------------------------------------------
def ratio(part: Decimal, whole: Decimal, reason: str) -> KpiValue:
    if whole <= 0:
        return KpiValue(None, reason)
    return KpiValue((part / whole).quantize(_RATIO, rounding=ROUND_HALF_UP))


def money_ratio(part: Decimal, whole: Decimal, reason: str) -> KpiValue:
    if whole <= 0:
        return KpiValue(None, reason)
    return KpiValue(money(part / whole))


def _in(day: date, start: date, end: date) -> bool:
    return start <= day <= end


def _sum(values: list[Decimal]) -> Decimal:
    return money(sum(values, Decimal(0)))


def _paid_net(expense: MarketingExpense) -> Decimal:
    """The net part of what was actually paid for an expense."""
    paid = expense.paid_amount or Decimal(0)
    if paid <= 0 or expense.amount_gross <= 0:
        return Decimal(0)
    return paid * expense.amount_net / expense.amount_gross


def days_elapsed(program: GrowthProgram, today: date) -> int:
    if today < program.start_date:
        return 0
    return min((today - program.start_date).days + 1, program.duration_days)


# --- KPIs ---------------------------------------------------------------------
def compute_kpis(facts: Facts, start: date, end: date) -> Kpis:
    leads = [lead for lead in facts.leads if _in(lead.received_on, start, end)]
    paid_leads = [lead for lead in leads if lead.paid]
    relevant = [lead for lead in leads if lead.relevant]
    relevant_paid = [lead for lead in relevant if lead.paid]
    deals = [d for d in facts.deals if _in(d.closed_on, start, end)]
    live_expenses = [e for e in facts.expenses if e.archived_at is None]

    def spend(*types: ExpenseType) -> Decimal:
        return _sum(
            [accrued_in_window(e, start, end) for e in live_expenses if e.expense_type in types]
        )

    media = spend(ExpenseType.MEDIA)
    management = spend(ExpenseType.MANAGEMENT)
    marketing = spend(*ExpenseType)
    marketing_paid = _sum(
        [
            _paid_net(e)
            for e in live_expenses
            if e.paid_date is not None and _in(e.paid_date, start, end)
        ]
    )
    collected = _sum([c.amount_net for c in facts.collections if _in(c.paid_on, start, end)])
    deal_value = _sum([d.value_net for d in deals])
    deal_value_paid = _sum([d.value_net for d in deals if d.paid])
    new_clients = len({d.client_id for d in deals if d.first_for_client})

    quality: dict[str, int] = {q.value: 0 for q in LeadQuality}
    for lead in leads:
        quality[lead.quality.value] += 1

    no_leads = "אין לידים בתקופה"
    no_paid_leads = "אין לידים ממומנים בתקופה"
    no_media = "אין הוצאות מדיה בתקופה"
    return Kpis(
        start=start,
        end=end,
        leads=len(leads),
        leads_paid=len(paid_leads),
        leads_organic=len(leads) - len(paid_leads),
        relevant_leads=len(relevant),
        relevant_paid=len(relevant_paid),
        conversations=sum(1 for day in facts.conversations if _in(day, start, end)),
        deals_won=len(deals),
        new_clients=new_clients,
        deal_value_net=deal_value,
        deal_value_paid_net=deal_value_paid,
        collected_net=collected,
        media_spend_net=media,
        management_spend_net=management,
        marketing_spend_net=marketing,
        marketing_paid_net=marketing_paid,
        cash_after_marketing_net=money(collected - marketing_paid),
        cpl=money_ratio(media, Decimal(len(paid_leads)), no_paid_leads),
        qualified_cpl=money_ratio(
            media, Decimal(len(relevant_paid)), "אין לידים ממומנים רלוונטיים בתקופה"
        ),
        cac=money_ratio(media + management, Decimal(new_clients), "אין לקוחות חדשים בתקופה"),
        cost_per_deal=money_ratio(marketing, Decimal(len(deals)), "אין עסקאות שנסגרו בתקופה"),
        relevance_rate=ratio(Decimal(len(relevant)), Decimal(len(leads)), no_leads),
        conversion_rate=ratio(
            Decimal(sum(1 for lead in leads if lead.won)), Decimal(len(leads)), no_leads
        ),
        roas=ratio(deal_value_paid, media, no_media),
        value_to_investment=ratio(deal_value, marketing, "אין הוצאות שיווק בתקופה"),
        lead_quality=quality,
    )


_ACTUALS: dict[TargetMetric, str] = {
    TargetMetric.LEADS: "leads",
    TargetMetric.RELEVANT_LEADS: "relevant_leads",
    TargetMetric.CONVERSATIONS: "conversations",
    TargetMetric.DEALS_WON: "deals_won",
    TargetMetric.DEAL_VALUE_NET: "deal_value_net",
    TargetMetric.COLLECTED_NET: "collected_net",
}


def attainment(kpis: Kpis, targets: CurrentTargets, period: str) -> list[Attainment]:
    """Actual against the target in force, for every metric with a target."""
    rows: list[Attainment] = []
    for metric, attr in _ACTUALS.items():
        target = targets.value(metric, period)
        if target is None or target <= 0:
            continue
        actual = Decimal(getattr(kpis, attr))
        rows.append(
            Attainment(metric, actual, target, (actual / target).quantize(_RATIO, ROUND_HALF_UP))
        )
    cpl_target = targets.value(TargetMetric.CPL_NET, period)
    if cpl_target is not None and cpl_target > 0 and kpis.cpl.value is not None:
        rows.append(
            Attainment(
                TargetMetric.CPL_NET,
                kpis.cpl.value,
                cpl_target,
                (kpis.cpl.value / cpl_target).quantize(_RATIO, ROUND_HALF_UP),
                lower_is_better=True,
            )
        )
    return rows


# --- series -------------------------------------------------------------------
def program_weeks(program: GrowthProgram) -> list[ProgramWindow]:
    weeks: list[ProgramWindow] = []
    start = program.start_date
    n = 1
    while start <= program.end_date:
        end = min(start + timedelta(days=WEEK_DAYS - 1), program.end_date)
        weeks.append(ProgramWindow(f"week_{n}", start, end))
        start = end + timedelta(days=1)
        n += 1
    return weeks


def weekly_series(facts: Facts, program: GrowthProgram, today: date) -> list[WeekRow]:
    rows = []
    for i, week in enumerate(program_weeks(program), start=1):
        if week.start > today:
            break
        k = compute_kpis(facts, week.start, week.end)
        rows.append(
            WeekRow(
                week=i,
                start=week.start,
                end=week.end,
                leads=k.leads,
                relevant_leads=k.relevant_leads,
                deals_won=k.deals_won,
                deal_value_net=k.deal_value_net,
                collected_net=k.collected_net,
                media_spend_net=k.media_spend_net,
            )
        )
    return rows


def cumulative_series(
    facts: Facts, program: GrowthProgram, targets: CurrentTargets, today: date
) -> list[CumulativePoint]:
    """Running totals per day, against a straight-line pace to the
    program target (when one is set)."""
    value_target = targets.value(TargetMetric.DEAL_VALUE_NET, PROGRAM_PERIOD)
    collected_target = targets.value(TargetMetric.COLLECTED_NET, PROGRAM_PERIOD)
    value_by_day: dict[date, Decimal] = {}
    for d in facts.deals:
        value_by_day[d.closed_on] = value_by_day.get(d.closed_on, Decimal(0)) + d.value_net
    collected_by_day: dict[date, Decimal] = {}
    for c in facts.collections:
        collected_by_day[c.paid_on] = collected_by_day.get(c.paid_on, Decimal(0)) + c.amount_net

    points: list[CumulativePoint] = []
    value = collected = Decimal(0)
    last = min(today, program.end_date)
    day = program.start_date
    n = 0
    while day <= last:
        n += 1
        value += value_by_day.get(day, Decimal(0))
        collected += collected_by_day.get(day, Decimal(0))
        share = Decimal(n) / Decimal(program.duration_days)
        points.append(
            CumulativePoint(
                day=day,
                deal_value_net=money(value),
                collected_net=money(collected),
                deal_value_target=money(value_target * share) if value_target else None,
                collected_target=money(collected_target * share) if collected_target else None,
            )
        )
        day += timedelta(days=1)
    return points


# --- weekly review --------------------------------------------------------------
def checkpoint_for(program: GrowthProgram, week_start: date, week_end: date) -> Checkpoint:
    """The checkpoint (day 14, 30 or 60 of the program) that falls in the week."""
    first = (week_start - program.start_date).days + 1
    last = (week_end - program.start_date).days + 1
    for day in reversed(CHECKPOINT_DAYS):
        if first <= day <= last:
            return Checkpoint(str(day))
    return Checkpoint.NONE


def week_containing(program: GrowthProgram, day: date) -> ProgramWindow | None:
    for week in program_weeks(program):
        if week.start <= day <= week.end:
            return week
    return None


def to_json(value: Any) -> Any:
    """Dataclasses to plain JSON (Decimal and date as strings) for snapshots."""
    if hasattr(value, "__dataclass_fields__"):
        return to_json(asdict(value))
    if isinstance(value, dict):
        return {str(k): to_json(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [to_json(v) for v in value]
    if isinstance(value, Decimal | date):
        return str(value)
    if isinstance(value, StrEnum):
        return value.value
    return value


@dataclass(slots=True)
class ReviewDecision:
    decision: str
    owner: str | None = None
    due_date: date | None = None


@dataclass(slots=True)
class GrowthReview:
    id: uuid.UUID
    user_id: uuid.UUID
    program_id: uuid.UUID
    week_start: date
    week_end: date
    day_index: int
    checkpoint: Checkpoint
    metrics: dict[str, Any]
    targets_version: int
    status: ReviewStatus
    decisions: list[ReviewDecision]
    created_at: datetime
    updated_at: datetime
    conclusions: str | None = None
    finalized_at: datetime | None = None
