"""GROWTH stage 4: alerts, raised from the existing reminders sweep
(`/internal/reminders/run`) — no new scheduler job.

At most one run an hour (a Redis key), and every alert has a stable
`related_id` (uuid5 of kind, entity and period), so the same alert is never
raised twice. Alerts go to the in-app bell only: no email, nothing to a
client, and no budget is ever changed. Thresholds come from the program's
`settings`, with the defaults below.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.application.ports.cache import CachePort
from app.application.ports.growth_deals_repository import GrowthDealsRepositoryPort
from app.application.ports.growth_repository import GrowthRepositoryPort
from app.application.ports.growth_review_repository import GrowthReviewRepositoryPort
from app.application.ports.notification_repository import NotificationRepositoryPort
from app.application.ports.user_repository import UserRepositoryPort
from app.application.use_cases.growth_budget import GrowthBudgetUseCase
from app.application.use_cases.growth_kpis import GrowthKpiUseCase, alert_settings
from app.core.logging import get_logger
from app.domain.entities import NotificationKind
from app.domain.growth import GrowthProgram, LeadFilter, LeadStatus, ProgramStatus
from app.domain.growth_budget import PROGRAM_PERIOD, TargetMetric
from app.domain.growth_deals import DealFilter, DealStatus, deal_totals
from app.domain.growth_kpi import days_elapsed, program_weeks, week_containing

logger = get_logger(__name__)

RUN_LOCK_KEY = "growth:alerts:last-run"
RUN_INTERVAL_SECONDS = 3600

TARGET_GAP_MIN_DAY = 7

_CLOSED_LEAD_STATUSES = {LeadStatus.WON, LeadStatus.LOST, LeadStatus.NOT_RELEVANT}
_GAP_METRICS = {
    TargetMetric.LEADS: "leads",
    TargetMetric.DEAL_VALUE_NET: "deal_value_net",
    TargetMetric.COLLECTED_NET: "collected_net",
}
_METRIC_LABELS = {
    TargetMetric.LEADS: "לידים",
    TargetMetric.DEAL_VALUE_NET: "שווי עסקאות",
    TargetMetric.COLLECTED_NET: "גבייה",
}
_SCAN_LIMIT = 10_000


def _key(*parts: object) -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_URL, "growth-alert:" + ":".join(str(p) for p in parts))


@dataclass(slots=True)
class Alert:
    kind: NotificationKind
    related_id: uuid.UUID
    title: str
    body: str


class GrowthAlertsUseCase:
    def __init__(
        self,
        users: UserRepositoryPort,
        growth: GrowthRepositoryPort,
        deals: GrowthDealsRepositoryPort,
        reviews: GrowthReviewRepositoryPort,
        budget: GrowthBudgetUseCase,
        kpis: GrowthKpiUseCase,
        notifications: NotificationRepositoryPort,
        cache: CachePort | None,
    ) -> None:
        self._users = users
        self._growth = growth
        self._deals = deals
        self._reviews = reviews
        self._budget = budget
        self._kpis = kpis
        self._notifications = notifications
        self._cache = cache

    async def _already_ran(self, now: datetime) -> bool:
        """Hourly lock in the cache. If the cache is down, run anyway: every
        alert is keyed and raised once, so an extra run adds no duplicates."""
        assert self._cache is not None
        try:
            if await self._cache.get(RUN_LOCK_KEY) is not None:
                return True
            await self._cache.set(RUN_LOCK_KEY, now.isoformat(), ttl_seconds=RUN_INTERVAL_SECONDS)
        except Exception as exc:
            logger.warning("growth_alerts_lock_unavailable", error=type(exc).__name__)
        return False

    async def execute(self, now: datetime | None = None, force: bool = False) -> int:
        """Returns how many new notifications were raised. Skips (returns 0)
        if it already ran within the hour, unless `force`."""
        now = now or datetime.now(UTC)
        if not force and self._cache is not None and await self._already_ran(now):
            return 0
        raised = 0
        for user in await self._users.list_all():
            for program in await self._growth.list_programs(user.id):
                if program.status is not ProgramStatus.ACTIVE:
                    continue
                try:
                    alerts = await self.alerts_for(user.id, program, now)
                except Exception:  # one bad program must not stop the sweep
                    logger.exception("growth_alerts_failed", program_id=str(program.id))
                    continue
                for alert in alerts:
                    if await self._notifications.exists(user.id, alert.kind, alert.related_id):
                        continue
                    await self._notifications.create(
                        user.id, alert.kind, alert.related_id, alert.title, alert.body
                    )
                    raised += 1
        return raised

    async def alerts_for(
        self, user_id: uuid.UUID, program: GrowthProgram, now: datetime
    ) -> list[Alert]:
        today = now.date()
        alerts: list[Alert] = []
        alerts += await self._budget_alerts(user_id, program, today)
        alerts += await self._lead_alerts(user_id, program, now)
        alerts += await self._collection_alerts(user_id, program, today)
        alerts += await self._target_alerts(user_id, program, today)
        alerts += await self._review_alerts(user_id, program, today)
        return alerts

    # --- budget and commitments ----------------------------------------------
    async def _budget_alerts(
        self, user_id: uuid.UUID, program: GrowthProgram, today: date
    ) -> list[Alert]:
        summary = await self._budget.budget_summary(user_id, program.id, today)
        alerts = []
        for window in summary.windows:
            for line in window.lines:
                if line.over_budget and line.budget_net is not None:
                    alerts.append(
                        Alert(
                            NotificationKind.GROWTH_BUDGET_OVERRUN,
                            _key("budget", program.id, window.period, line.expense_type),
                            "חריגת תקציב",
                            f"{program.name}: הוצאות {_TYPE_LABELS[line.expense_type.value]} "
                            f"{line.accrued_net} ₪ מול תקציב {line.budget_net} ₪ "
                            f"({_period_label(window.period)}).",
                        )
                    )
        for expense in summary.commitments.upcoming:
            what = expense.description or _TYPE_LABELS[expense.expense_type.value]
            alerts.append(
                Alert(
                    NotificationKind.GROWTH_COMMITMENT_UPCOMING,
                    expense.id,
                    "התחייבות שיווק לתשלום בקרוב",
                    f"{program.name}: {what} {expense.unpaid_gross} ₪ "
                    f"לחיוב ב-{expense.charge_date}.",
                )
            )
        return alerts

    # --- leads ----------------------------------------------------------------
    async def _lead_alerts(
        self, user_id: uuid.UUID, program: GrowthProgram, now: datetime
    ) -> list[Alert]:
        hours = alert_settings(program).untreated_lead_hours
        alerts = []
        new_leads = await self._growth.list_leads(
            user_id,
            LeadFilter(program_id=program.id, statuses=[LeadStatus.NEW], unique_only=True),
            _SCAN_LIMIT,
            0,
        )
        cutoff = now - timedelta(hours=hours)
        for lead in new_leads.items:
            if lead.last_contact_at is None and lead.received_at <= cutoff:
                alerts.append(
                    Alert(
                        NotificationKind.GROWTH_LEAD_UNTREATED,
                        lead.id,
                        "ליד שלא טופל",
                        f"{lead.name} ממתין יותר מ-{hours} שעות בלי מגע.",
                    )
                )
        due = await self._growth.list_leads(
            user_id,
            LeadFilter(program_id=program.id, follow_up_due_before=now, unique_only=True),
            _SCAN_LIMIT,
            0,
        )
        for lead in due.items:
            if lead.status in _CLOSED_LEAD_STATUSES or lead.next_follow_up_at is None:
                continue
            alerts.append(
                Alert(
                    NotificationKind.GROWTH_FOLLOW_UP_DUE,
                    _key("follow-up", lead.id, lead.next_follow_up_at.isoformat()),
                    "הגיע מועד מעקב",
                    f"מעקב מול {lead.name}.",
                )
            )
        return alerts

    # --- collection -------------------------------------------------------------
    async def _collection_alerts(
        self, user_id: uuid.UUID, program: GrowthProgram, today: date
    ) -> list[Alert]:
        deals, _ = await self._deals.list_deals(
            user_id,
            DealFilter(program_id=program.id, statuses=[DealStatus.WON]),
            _SCAN_LIMIT,
            0,
        )
        ids = [d.id for d in deals]
        links = defaultdict(list)
        for link in await self._deals.list_links(user_id, ids):
            links[link.deal_id].append(link)
        schedule = defaultdict(list)
        for item in await self._deals.list_schedule(ids):
            schedule[item.deal_id].append(item)
        alerts = []
        for deal in deals:
            past_due = [s for s in schedule[deal.id] if s.due_date < today]
            if not past_due:
                continue
            totals = deal_totals(deal, links[deal.id], schedule[deal.id], [])
            owed = sum((s.amount_net for s in past_due), Decimal(0))
            if totals.balance_net > 0 and totals.collected_net < owed:
                latest = max(s.due_date for s in past_due)
                alerts.append(
                    Alert(
                        NotificationKind.GROWTH_COLLECTION_OVERDUE,
                        _key("collection", deal.id, latest),
                        "איחור בגבייה",
                        f"{deal.title}: נגבו {totals.collected_net} ₪ מתוך {owed} ₪ "
                        f"שמועדם עבר (עד {latest}).",
                    )
                )
        return alerts

    # --- targets ----------------------------------------------------------------
    async def _target_alerts(
        self, user_id: uuid.UUID, program: GrowthProgram, today: date
    ) -> list[Alert]:
        elapsed = days_elapsed(program, today)
        if elapsed < TARGET_GAP_MIN_DAY:
            return []
        kpis, targets = await self._kpis.program_kpis(
            user_id, program, program.start_date, today, today
        )
        week = week_containing(program, today)
        week_key = week.start if week else today
        alerts = []
        gap = alert_settings(program).target_gap_ratio
        pace = Decimal(elapsed) / Decimal(program.duration_days)
        for metric, attr in _GAP_METRICS.items():
            target = targets.value(metric, PROGRAM_PERIOD)
            if not target:
                continue
            expected = target * pace
            actual = Decimal(getattr(kpis, attr))
            if actual < expected * (Decimal(1) - gap):
                alerts.append(
                    Alert(
                        NotificationKind.GROWTH_TARGET_GAP,
                        _key("target-gap", program.id, metric, week_key),
                        "פער מהיעד",
                        f"{program.name}: {_METRIC_LABELS[metric]} {actual.normalize():f} "
                        f"מול קצב צפוי של {expected.quantize(Decimal(1)):f} "
                        f"ביום {elapsed} (יעד {target.normalize():f}).",
                    )
                )
        cpl_target = targets.value(TargetMetric.CPL_NET, PROGRAM_PERIOD)
        if cpl_target and kpis.cpl.value is not None and kpis.cpl.value > cpl_target:
            alerts.append(
                Alert(
                    NotificationKind.GROWTH_CPL_OVER_TARGET,
                    _key("cpl", program.id, week_key),
                    "CPL מעל היעד",
                    f"{program.name}: CPL {kpis.cpl.value} ₪ מול יעד {cpl_target} ₪.",
                )
            )
        return alerts

    # --- weekly review ------------------------------------------------------------
    async def _review_alerts(
        self, user_id: uuid.UUID, program: GrowthProgram, today: date
    ) -> list[Alert]:
        ended = [w for w in program_weeks(program) if w.end < today]
        if not ended:
            return []
        last = ended[-1]
        reviews = await self._reviews.list_reviews(user_id, program.id)
        if any(r.week_start == last.start for r in reviews):
            return []
        return [
            Alert(
                NotificationKind.GROWTH_WEEKLY_REVIEW,
                _key("review", program.id, last.start),
                "סקירה שבועית ממתינה",
                f"{program.name}: השבוע {last.start} עד {last.end} הסתיים. "
                "אפשר לפתוח סקירה במסך צמיחה.",
            )
        ]


_TYPE_LABELS = {
    "media": "מדיה",
    "management": "ניהול",
    "creative": "קריאייטיב",
    "tools": "כלים",
    "other": "אחר",
}


def _period_label(period: str) -> str:
    if period == PROGRAM_PERIOD:
        return "כל התוכנית"
    return "חודש " + period.removeprefix("month_")
