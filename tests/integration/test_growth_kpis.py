"""GROWTH stage 4 against a real Postgres: dashboard KPIs from real rows,
source filter, weekly reviews with a frozen snapshot, and alerts that are
raised once."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.growth_alerts import GrowthAlertsUseCase
from app.application.use_cases.growth_budget import GrowthBudgetUseCase
from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.application.use_cases.growth_deals import GrowthDealsUseCase
from app.application.use_cases.growth_kpis import GrowthKpiUseCase, KpiFilter
from app.core.exceptions import ConflictError
from app.domain.entities import NotificationKind, User
from app.domain.growth import (
    CampaignChannel,
    LeadActivityKind,
    LeadSource,
    LeadStatus,
    ProgramStatus,
)
from app.domain.growth_budget import ExpenseType, TargetMetric
from app.domain.growth_deals import DealStatus
from app.domain.growth_kpi import ReviewDecision, ReviewStatus
from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from app.infrastructure.db.repositories.growth_budget_repository import (
    SqlAlchemyGrowthBudgetRepository,
)
from app.infrastructure.db.repositories.growth_deals_repository import (
    SqlAlchemyGrowthDealsRepository,
)
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.growth_review_repository import (
    SqlAlchemyGrowthReviewRepository,
)
from app.infrastructure.db.repositories.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from app.infrastructure.db.repositories.project_repository import SqlAlchemyProjectRepository
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from tests.integration.conftest import requires_postgres

pytestmark = requires_postgres

NOW = datetime.now(UTC)
TODAY = NOW.date()
START = TODAY - timedelta(days=20)


class _Cache:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> None:
        self.data[key] = value

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)


class _Setup:
    def __init__(self, session: AsyncSession) -> None:
        growth = SqlAlchemyGrowthRepository(session)
        clients = SqlAlchemyClientRepository(session)
        projects = SqlAlchemyProjectRepository(session)
        deals_repo = SqlAlchemyGrowthDealsRepository(session)
        budget_repo = SqlAlchemyGrowthBudgetRepository(session)
        reviews = SqlAlchemyGrowthReviewRepository(session)
        self.clients = clients
        self.notifications = SqlAlchemyNotificationRepository(session)
        self.crm = GrowthCrmUseCase(growth, clients, projects, None)
        self.deals = GrowthDealsUseCase(deals_repo, growth, self.crm, clients, projects)
        self.budget = GrowthBudgetUseCase(budget_repo, growth)
        self.kpis = GrowthKpiUseCase(growth, deals_repo, budget_repo, reviews)
        self.cache = _Cache()
        self.alerts = GrowthAlertsUseCase(
            SqlAlchemyUserRepository(session),
            growth,
            deals_repo,
            reviews,
            self.budget,
            self.kpis,
            self.notifications,
            self.cache,
        )


async def _user(session: AsyncSession, tag: str) -> User:
    return await SqlAlchemyUserRepository(session).create(
        f"sub-kpi-{tag}-{uuid.uuid4()}", f"{tag}-{uuid.uuid4()}@example.com", "Owner"
    )


async def _seed(setup: _Setup, user: User) -> uuid.UUID:
    program = await setup.crm.create_program(user.id, name="GROWTH 60", start_date=START)
    await setup.crm.update_program(user.id, program.id, status=ProgramStatus.ACTIVE)
    campaign = await setup.crm.create_campaign(
        user.id, program_id=program.id, name="Meta", channel=CampaignChannel.META, is_paid=True
    )
    when = NOW - timedelta(days=10)

    async def lead(name: str, **extra: object) -> uuid.UUID:
        created = await setup.crm.create_lead(
            user.id, program_id=program.id, name=name, received_at=when, **extra
        )
        return created.lead.id

    paid_won = await lead("ממומן שנסגר", campaign_id=campaign.id, source=LeadSource.OTHER)
    paid_relevant = await lead("ממומן רלוונטי", source=LeadSource.PAID)
    await lead("ממומן לא רלוונטי", source=LeadSource.PAID)
    organic = await lead("אורגני", source=LeadSource.ORGANIC)
    duplicate = await lead("כפול", source=LeadSource.PAID)
    await setup.crm.mark_duplicate(user.id, duplicate, paid_relevant)

    for lead_id in (paid_won, paid_relevant, organic):
        await setup.crm.change_status(user.id, lead_id, LeadStatus.CONTACTED)
        await setup.crm.change_status(user.id, lead_id, LeadStatus.RELEVANT)
    await setup.crm.add_activity(
        user.id, paid_won, kind=LeadActivityKind.MEETING, summary="פגישה", occurred_at=when
    )
    await setup.crm.add_activity(
        user.id, organic, kind=LeadActivityKind.NOTE, summary="הערה", occurred_at=when
    )

    client = await setup.clients.create(user.id, "ביסטרו")
    await setup.crm.link_client(user.id, paid_won, client.id)
    deal = await setup.deals.create_deal(
        user.id,
        lead_id=paid_won,
        title="Menu Profit",
        price_net=Decimal("3900"),
        status=DealStatus.WON,
        program_id=program.id,
    )
    await setup.deals.add_manual_payment(
        user.id, deal.deal.id, amount_gross=Decimal("1180"), paid_at=TODAY
    )
    await setup.budget.set_targets(
        user.id,
        program.id,
        [
            (TargetMetric.LEADS, "program", Decimal("80")),
            (TargetMetric.BUDGET_MEDIA_NET, "month_1", Decimal("100")),
        ],
    )
    await setup.budget.create_expense(
        user.id,
        program.id,
        expense_type=ExpenseType.MEDIA,
        campaign_id=campaign.id,
        period_start=START,
        period_end=TODAY,
        amount_net=Decimal("300"),
    )
    return program.id


async def test_dashboard_from_real_rows(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "dash")
    program_id = await _seed(setup, user)

    d = await setup.kpis.dashboard(user.id, program_id, KpiFilter(period="program"), TODAY)
    k = d.kpis
    assert d.days_elapsed == 21 and d.days_remaining == 39
    assert (k.leads, k.leads_paid, k.leads_organic) == (4, 3, 1)  # duplicate left out
    assert (k.relevant_leads, k.relevant_paid) == (3, 2)
    assert k.conversations == 1  # a note is not a conversation
    assert (k.deals_won, k.new_clients) == (1, 1)
    assert k.deal_value_paid_net == Decimal("3900.00")  # paid through its campaign
    assert k.collected_net == Decimal("1000.00")
    assert k.media_spend_net == Decimal("300.00")
    assert k.cpl.value == Decimal("100.00")
    assert k.conversion_rate.value == Decimal("0.2500")
    assert k.cac.value == Decimal("300.00")
    leads_row = next(a for a in d.attainment if a.metric is TargetMetric.LEADS)
    assert leads_row.ratio == Decimal("0.0500")
    assert d.position.collection_balance_net == Decimal("2900.00")

    organic = await setup.kpis.dashboard(
        user.id, program_id, KpiFilter(period="program", source=LeadSource.ORGANIC), TODAY
    )
    assert organic.kpis.leads == 1 and organic.kpis.deals_won == 0
    assert organic.kpis.media_spend_net == Decimal("0.00")
    assert organic.kpis.cpl.value is None

    charts = await setup.kpis.charts(user.id, program_id, KpiFilter(), TODAY)
    assert len(charts.cumulative) == 21
    assert charts.cumulative[-1].deal_value_net == Decimal("3900.00")
    assert sum(w.leads for w in charts.weekly) == 4


async def test_weekly_review_freezes_on_finalize(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "review")
    program_id = await _seed(setup, user)

    review = await setup.kpis.create_review(user.id, program_id, START + timedelta(days=8), TODAY)
    assert review.week_start == START + timedelta(days=7)
    assert review.checkpoint.value == "14" and review.status is ReviewStatus.DRAFT
    assert review.metrics["cumulative"]["leads"] == 4
    assert review.targets_version == 1
    with pytest.raises(ConflictError):
        await setup.kpis.create_review(user.id, program_id, START + timedelta(days=9), TODAY)

    updated = await setup.kpis.update_review(
        user.id,
        review.id,
        conclusions="איכות לידים טובה",
        decisions=[ReviewDecision("להגדיל קריאייטיב", "אלמוג", TODAY)],
        today=TODAY,
    )
    assert updated.decisions[0].owner == "אלמוג"
    final = await setup.kpis.finalize_review(user.id, review.id, TODAY)
    assert final.status is ReviewStatus.FINAL and final.finalized_at is not None
    frozen = final.metrics

    await setup.budget.set_targets(
        user.id, program_id, [(TargetMetric.LEADS, "program", Decimal("90"))]
    )
    again = await setup.kpis.get_review(user.id, review.id)
    assert again.metrics == frozen and again.targets_version == 1
    with pytest.raises(ConflictError):
        await setup.kpis.update_review(user.id, review.id, conclusions="שינוי")


async def test_alerts_raise_once(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "alerts")
    program_id = await _seed(setup, user)
    program = await setup.crm.update_program(
        user.id, program_id, settings={"untreated_lead_hours": 48}
    )

    alerts = await setup.alerts.alerts_for(user.id, program, NOW)
    kinds = {a.kind for a in alerts}
    assert NotificationKind.GROWTH_BUDGET_OVERRUN in kinds  # 300 media vs 100
    assert NotificationKind.GROWTH_LEAD_UNTREATED in kinds  # new for 10 days
    assert NotificationKind.GROWTH_WEEKLY_REVIEW in kinds  # two weeks ended, no review
    assert NotificationKind.GROWTH_TARGET_GAP in kinds  # 4 of 80 leads at day 21
    untreated = [a for a in alerts if a.kind is NotificationKind.GROWTH_LEAD_UNTREATED]
    assert len(untreated) == 1  # only the one never contacted and still new

    first = await setup.alerts.execute(NOW, force=True)
    assert first >= len(alerts)  # other users' programs may add more
    for alert in alerts:
        assert await setup.notifications.exists(user.id, alert.kind, alert.related_id)
    again = [
        a
        for a in await setup.alerts.alerts_for(user.id, program, NOW)
        if not await setup.notifications.exists(user.id, a.kind, a.related_id)
    ]
    assert again == []

    # The hourly lock: a second run within the hour does nothing.
    setup.cache.data.clear()
    await setup.alerts.execute(NOW)
    assert await setup.alerts.execute(NOW) == 0

    # Cache down: the lock is skipped and the run still happens, without
    # raising anything twice (every alert is keyed).
    async def _down(*_: object, **__: object) -> None:
        raise ConnectionError("cache down")

    setup.cache.get = _down  # type: ignore[method-assign]
    assert await setup.alerts.execute(NOW) == 0
