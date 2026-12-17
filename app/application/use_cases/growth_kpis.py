"""GROWTH stage 4: dashboard KPIs, chart series and weekly reviews.

Reads only: leads, deals, payments, expenses and targets the earlier stages
already record. Formulas live in `app/domain/growth_kpi.py`; this use case
gathers the facts for a program and a filter (period, service, source,
campaign) and hands them over.

A weekly review keeps a snapshot of the numbers. While it is a draft the
snapshot is refreshed on every save; finalizing freezes it, with the target
version that was in force, and it can't be edited afterwards.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.application.ports.growth_budget_repository import GrowthBudgetRepositoryPort
from app.application.ports.growth_deals_repository import GrowthDealsRepositoryPort
from app.application.ports.growth_repository import GrowthRepositoryPort
from app.application.ports.growth_review_repository import GrowthReviewRepositoryPort
from app.application.use_cases.growth_budget import UPCOMING_DAYS_SETTING, upcoming_days
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.domain.growth import (
    RELEVANT_STAGES,
    GrowthProgram,
    LeadActivityKind,
    LeadFilter,
    LeadSource,
)
from app.domain.growth_budget import (
    PROGRAM_PERIOD,
    CurrentTargets,
    ExpenseFilter,
    current_targets,
    is_valid_period,
    program_windows,
)
from app.domain.growth_deals import (
    DealFilter,
    DealStatus,
    PaymentLinkKind,
    deal_totals,
    money,
)
from app.domain.growth_kpi import (
    Attainment,
    CollectionFact,
    CumulativePoint,
    DealFact,
    Facts,
    GrowthReview,
    Kpis,
    LeadFact,
    ReviewDecision,
    ReviewStatus,
    WeekRow,
    attainment,
    checkpoint_for,
    compute_kpis,
    cumulative_series,
    days_elapsed,
    program_weeks,
    to_json,
    week_containing,
    weekly_series,
)

_SCAN_LIMIT = 10_000

UNTREATED_HOURS_SETTING = "untreated_lead_hours"
TARGET_GAP_SETTING = "target_gap_ratio"
DEFAULT_UNTREATED_HOURS = 24
DEFAULT_TARGET_GAP = Decimal("0.2")
"""Alert when actual is more than 20% behind a straight-line pace to target."""
_CONVERSATION_KINDS = {LeadActivityKind.CALL, LeadActivityKind.MEETING}
EXPECTED_COLLECTION_DAYS = 30


def _today() -> date:
    return datetime.now(UTC).date()


@dataclass(slots=True)
class KpiFilter:
    period: str | None = None
    """"program", "month_N", or None for the custom dates below."""
    date_from: date | None = None
    date_to: date | None = None
    service_id: uuid.UUID | None = None
    source: LeadSource | None = None
    campaign_id: uuid.UUID | None = None


@dataclass(slots=True)
class AlertSettings:
    """Alert thresholds: the program's own values, or the defaults."""

    untreated_lead_hours: int
    upcoming_commitment_days: int
    target_gap_ratio: Decimal


def alert_settings(program: GrowthProgram) -> AlertSettings:
    hours = program.settings.get(UNTREATED_HOURS_SETTING)
    if not (isinstance(hours, int) and not isinstance(hours, bool) and 1 <= hours <= 720):
        hours = DEFAULT_UNTREATED_HOURS
    try:
        gap = Decimal(str(program.settings.get(TARGET_GAP_SETTING, DEFAULT_TARGET_GAP)))
    except ArithmeticError:
        gap = DEFAULT_TARGET_GAP
    if not Decimal(0) <= gap < Decimal(1):
        gap = DEFAULT_TARGET_GAP
    return AlertSettings(
        untreated_lead_hours=hours,
        upcoming_commitment_days=upcoming_days(program),
        target_gap_ratio=gap,
    )


@dataclass(slots=True)
class AlertSettingsUpdate:
    given: set[str]
    untreated_lead_hours: int | None = None
    upcoming_commitment_days: int | None = None
    target_gap_ratio: Decimal | None = None


@dataclass(slots=True)
class OpenPosition:
    open_deals: int
    open_deals_value_net: Decimal
    collection_balance_net: Decimal
    """Value of won deals after credits, less what was collected."""
    expected_collection_net: Decimal
    """Scheduled payments due in the next 30 days, capped by each deal's balance."""


@dataclass(slots=True)
class Dashboard:
    program: GrowthProgram
    period: str | None
    start: date
    end: date
    days_elapsed: int
    days_remaining: int
    targets_version: int
    kpis: Kpis
    attainment: list[Attainment]
    position: OpenPosition


@dataclass(slots=True)
class Charts:
    weekly: list[WeekRow]
    cumulative: list[CumulativePoint]


@dataclass(slots=True)
class _Gathered:
    facts: Facts
    targets: CurrentTargets
    position: OpenPosition


class GrowthKpiUseCase:
    def __init__(
        self,
        growth: GrowthRepositoryPort,
        deals: GrowthDealsRepositoryPort,
        budget: GrowthBudgetRepositoryPort,
        reviews: GrowthReviewRepositoryPort,
    ) -> None:
        self._growth = growth
        self._deals = deals
        self._budget = budget
        self._reviews = reviews

    # --- dashboard ------------------------------------------------------------
    async def dashboard(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        kpi_filter: KpiFilter,
        today: date | None = None,
    ) -> Dashboard:
        today = today or _today()
        program = await self._program(user_id, program_id)
        start, end = self._window(program, kpi_filter)
        data = await self._gather(user_id, program, kpi_filter, today)
        kpis = compute_kpis(data.facts, start, end)
        elapsed = days_elapsed(program, today)
        return Dashboard(
            program=program,
            period=kpi_filter.period,
            start=start,
            end=end,
            days_elapsed=elapsed,
            days_remaining=program.duration_days - elapsed,
            targets_version=data.targets.version,
            kpis=kpis,
            attainment=(
                attainment(kpis, data.targets, kpi_filter.period) if kpi_filter.period else []
            ),
            position=data.position,
        )

    async def charts(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        kpi_filter: KpiFilter,
        today: date | None = None,
    ) -> Charts:
        today = today or _today()
        program = await self._program(user_id, program_id)
        data = await self._gather(user_id, program, kpi_filter, today)
        return Charts(
            weekly=weekly_series(data.facts, program, today),
            cumulative=cumulative_series(data.facts, program, data.targets, today),
        )

    # --- weekly reviews -------------------------------------------------------
    async def list_reviews(self, user_id: uuid.UUID, program_id: uuid.UUID) -> list[GrowthReview]:
        await self._program(user_id, program_id)
        return await self._reviews.list_reviews(user_id, program_id)

    async def get_review(self, user_id: uuid.UUID, review_id: uuid.UUID) -> GrowthReview:
        review = await self._reviews.get_review(user_id, review_id)
        if review is None:
            raise NotFoundError("הסקירה לא נמצאה.", details={"id": str(review_id)})
        return review

    async def create_review(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        week_of: date | None = None,
        today: date | None = None,
    ) -> GrowthReview:
        """Opens the review of the program week holding `week_of` (default:
        today). One review per week."""
        today = today or _today()
        program = await self._program(user_id, program_id)
        week = week_containing(program, week_of or today)
        if week is None:
            raise ValidationError("התאריך מחוץ לתקופת התוכנית.")
        if week.start > today:
            raise ValidationError("אי אפשר לפתוח סקירה לשבוע שעוד לא התחיל.")
        existing = await self._reviews.list_reviews(user_id, program_id)
        if any(r.week_start == week.start for r in existing):
            raise ConflictError("כבר קיימת סקירה לשבוע הזה.")
        snapshot, version = await self._snapshot(user_id, program, week.start, week.end, today)
        return await self._reviews.create_review(
            user_id,
            program_id=program_id,
            week_start=week.start,
            week_end=week.end,
            day_index=(week.end - program.start_date).days + 1,
            checkpoint=checkpoint_for(program, week.start, week.end),
            metrics=snapshot,
            targets_version=version,
        )

    async def update_review(
        self,
        user_id: uuid.UUID,
        review_id: uuid.UUID,
        conclusions: str | None = None,
        decisions: list[ReviewDecision] | None = None,
        today: date | None = None,
    ) -> GrowthReview:
        review = await self._draft(user_id, review_id)
        program = await self._program(user_id, review.program_id)
        snapshot, version = await self._snapshot(
            user_id, program, review.week_start, review.week_end, today or _today()
        )
        fields: dict[str, Any] = {"metrics": snapshot, "targets_version": version}
        if conclusions is not None:
            fields["conclusions"] = conclusions or None
        if decisions is not None:
            fields["decisions"] = decisions
        return await self._reviews.update_review(user_id, review_id, **fields)

    async def finalize_review(
        self, user_id: uuid.UUID, review_id: uuid.UUID, today: date | None = None
    ) -> GrowthReview:
        review = await self._draft(user_id, review_id)
        program = await self._program(user_id, review.program_id)
        snapshot, version = await self._snapshot(
            user_id, program, review.week_start, review.week_end, today or _today()
        )
        return await self._reviews.update_review(
            user_id,
            review_id,
            metrics=snapshot,
            targets_version=version,
            status=ReviewStatus.FINAL,
            finalized_at=datetime.now(UTC),
        )

    # --- alert thresholds -------------------------------------------------------
    async def get_alert_settings(self, user_id: uuid.UUID, program_id: uuid.UUID) -> AlertSettings:
        return alert_settings(await self._program(user_id, program_id))

    async def update_alert_settings(
        self, user_id: uuid.UUID, program_id: uuid.UUID, values: AlertSettingsUpdate
    ) -> AlertSettings:
        """Only the keys given change; `None` restores the default."""
        program = await self._program(user_id, program_id)
        settings = dict(program.settings)
        gap = values.target_gap_ratio
        for key, value in (
            (UNTREATED_HOURS_SETTING, values.untreated_lead_hours),
            (UPCOMING_DAYS_SETTING, values.upcoming_commitment_days),
            (TARGET_GAP_SETTING, str(gap) if gap is not None else None),
        ):
            if key not in values.given:
                continue
            if value is None:
                settings.pop(key, None)
            else:
                settings[key] = value
        updated = await self._growth.update_program(user_id, program_id, settings=settings)
        return alert_settings(updated)

    # --- shared with alerts -----------------------------------------------------
    async def program_kpis(
        self, user_id: uuid.UUID, program: GrowthProgram, start: date, end: date, today: date
    ) -> tuple[Kpis, CurrentTargets]:
        data = await self._gather(user_id, program, KpiFilter(), today)
        return compute_kpis(data.facts, start, end), data.targets

    # --- helpers ----------------------------------------------------------------
    async def _snapshot(
        self, user_id: uuid.UUID, program: GrowthProgram, start: date, end: date, today: date
    ) -> tuple[dict[str, Any], int]:
        data = await self._gather(user_id, program, KpiFilter(), today)
        week = compute_kpis(data.facts, start, end)
        weeks = program_weeks(program)
        index = next(i for i, w in enumerate(weeks) if w.start == start)
        previous = (
            compute_kpis(data.facts, weeks[index - 1].start, weeks[index - 1].end)
            if index > 0
            else None
        )
        cumulative = compute_kpis(data.facts, program.start_date, end)
        snapshot = {
            "generated_at": datetime.now(UTC).isoformat(),
            "week": to_json(week),
            "previous_week": to_json(previous) if previous else None,
            "cumulative": to_json(cumulative),
            "target_gaps": to_json(attainment(cumulative, data.targets, PROGRAM_PERIOD)),
            "position": to_json(data.position),
        }
        return snapshot, data.targets.version

    async def _draft(self, user_id: uuid.UUID, review_id: uuid.UUID) -> GrowthReview:
        review = await self.get_review(user_id, review_id)
        if review.status is ReviewStatus.FINAL:
            raise ConflictError("הסקירה כבר נסגרה ואי אפשר לערוך אותה.")
        return review

    async def _program(self, user_id: uuid.UUID, program_id: uuid.UUID) -> GrowthProgram:
        program = await self._growth.get_program(user_id, program_id)
        if program is None:
            raise NotFoundError("התוכנית לא נמצאה.", details={"id": str(program_id)})
        return program

    @staticmethod
    def _window(program: GrowthProgram, f: KpiFilter) -> tuple[date, date]:
        if f.period is not None:
            if not is_valid_period(f.period, program):
                raise ValidationError(f"תקופה לא תקינה: {f.period}")
            window = next(w for w in program_windows(program) if w.period == f.period)
            return window.start, window.end
        start = f.date_from or program.start_date
        end = f.date_to or program.end_date
        if end < start:
            raise ValidationError("סוף התקופה לפני תחילתה.")
        return start, end

    async def _gather(
        self, user_id: uuid.UUID, program: GrowthProgram, f: KpiFilter, today: date
    ) -> _Gathered:
        campaigns = await self._growth.list_campaigns(
            user_id, program_id=program.id, include_archived=True
        )
        paid_campaigns = {c.id for c in campaigns if c.is_paid}

        lead_filter = LeadFilter(
            program_id=program.id, source=f.source, campaign_id=f.campaign_id, unique_only=True
        )
        leads = (await self._growth.list_leads(user_id, lead_filter, _SCAN_LIMIT, 0)).items
        reached = await self._growth.statuses_reached(user_id, lead_filter)

        all_won, _ = await self._deals.list_deals(
            user_id, DealFilter(statuses=[DealStatus.WON]), _SCAN_LIMIT, 0
        )
        first_by_client: dict[uuid.UUID, tuple[datetime, uuid.UUID]] = {}
        for d in all_won:
            if d.closed_at is None:
                continue
            key = (d.closed_at, d.id)
            if d.client_id not in first_by_client or key < first_by_client[d.client_id]:
                first_by_client[d.client_id] = key

        program_deals, _ = await self._deals.list_deals(
            user_id,
            DealFilter(program_id=program.id, service_id=f.service_id, campaign_id=f.campaign_id),
            _SCAN_LIMIT,
            0,
        )
        if f.source is not None:
            program_deals = [d for d in program_deals if d.source is f.source]
        deal_ids = [d.id for d in program_deals]
        links_by_deal = defaultdict(list)
        for link in await self._deals.list_links(user_id, deal_ids):
            links_by_deal[link.deal_id].append(link)
        schedule_by_deal = defaultdict(list)
        for item in await self._deals.list_schedule(deal_ids):
            schedule_by_deal[item.deal_id].append(item)

        won_leads: set[uuid.UUID] = set()
        deal_facts: list[DealFact] = []
        collections: list[CollectionFact] = []
        open_count = 0
        open_value = balance = expected = Decimal(0)
        horizon = today + timedelta(days=EXPECTED_COLLECTION_DAYS)
        for d in program_deals:
            totals = deal_totals(d, links_by_deal[d.id], schedule_by_deal[d.id], [])
            if d.status is DealStatus.OPEN:
                open_count += 1
                open_value += totals.value_net
            if d.status is not DealStatus.WON:
                continue
            if d.lead_id is not None:
                won_leads.add(d.lead_id)
            if d.closed_at is not None:
                deal_facts.append(
                    DealFact(
                        id=d.id,
                        client_id=d.client_id,
                        closed_on=d.closed_at.date(),
                        value_net=totals.value_net,
                        paid=d.source is LeadSource.PAID or d.campaign_id in paid_campaigns,
                        first_for_client=first_by_client.get(d.client_id, (None, None))[1] == d.id,
                    )
                )
            collections.extend(
                CollectionFact(link.paid_at, link.amount_net)
                for link in links_by_deal[d.id]
                if link.kind is PaymentLinkKind.RECEIPT and link.archived_at is None
            )
            if totals.balance_net > 0:
                balance += totals.balance_net
                due_soon = sum(
                    (s.amount_net for s in schedule_by_deal[d.id] if s.due_date <= horizon),
                    Decimal(0),
                )
                already = totals.collected_net
                expected += min(max(due_soon - already, Decimal(0)), totals.balance_net)

        lead_facts = [
            LeadFact(
                id=lead.id,
                received_on=lead.received_at.date(),
                paid=lead.source is LeadSource.PAID or lead.campaign_id in paid_campaigns,
                relevant=bool(reached.get(lead.id, set()) & RELEVANT_STAGES),
                won=lead.id in won_leads,
                quality=lead.quality,
            )
            for lead in leads
        ]
        conversations = [
            a.occurred_at.date()
            for a in await self._growth.list_activities_for_leads(
                user_id, [lead.id for lead in leads]
            )
            if a.kind in _CONVERSATION_KINDS
        ]

        # Marketing spend is not split by lead source, so it is only shown
        # with no source filter or with the paid one.
        expenses = (
            await self._budget.list_expenses(
                user_id, ExpenseFilter(program_id=program.id, campaign_id=f.campaign_id)
            )
            if f.source in (None, LeadSource.PAID)
            else []
        )
        targets = current_targets(await self._budget.list_targets(user_id, program.id))
        return _Gathered(
            facts=Facts(
                leads=lead_facts,
                deals=deal_facts,
                collections=collections,
                conversations=conversations,
                expenses=expenses,
            ),
            targets=targets,
            position=OpenPosition(
                open_deals=open_count,
                open_deals_value_net=money(open_value),
                collection_balance_net=money(balance),
                expected_collection_net=money(expected),
            ),
        )
