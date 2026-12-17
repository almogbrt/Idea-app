"""GROWTH stage 2 (deals, catalog, collection) against a real Postgres.

Covers the spec's acceptance cases for this stage: two deals for one
client, partial payment, credit, a cancelled payment that stops counting,
a deal with no attribution, and deleting a client that has a deal.
Collection is manual only (Green Invoice is not used by GROWTH).
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.application.use_cases.growth_deals import GrowthDealsUseCase
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.domain.entities import User
from app.domain.growth import LeadSource, LeadStatus
from app.domain.growth_deals import (
    DealCostKind,
    DealFilter,
    DealStatus,
    PaymentLinkKind,
)
from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from app.infrastructure.db.repositories.growth_deals_repository import (
    SqlAlchemyGrowthDealsRepository,
)
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.project_repository import SqlAlchemyProjectRepository
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from tests.integration.conftest import requires_postgres

pytestmark = requires_postgres

DAY = date(2026, 12, 10)


class _Setup:
    def __init__(self, session: AsyncSession) -> None:
        clients = SqlAlchemyClientRepository(session)
        projects = SqlAlchemyProjectRepository(session)
        growth = SqlAlchemyGrowthRepository(session)
        self.clients = clients
        self.crm = GrowthCrmUseCase(growth, clients, projects, None)
        self.deals = GrowthDealsUseCase(
            SqlAlchemyGrowthDealsRepository(session), growth, self.crm, clients, projects
        )


async def _user(session: AsyncSession, tag: str) -> User:
    return await SqlAlchemyUserRepository(session).create(
        f"sub-deals-{tag}-{uuid.uuid4()}", f"{tag}-{uuid.uuid4()}@example.com", "Owner"
    )


async def _client(setup: _Setup, user: User, name: str = "קפה דנה") -> uuid.UUID:
    return (await setup.clients.create(user.id, name)).id


async def test_two_deals_for_one_client_partial_payment_and_credit(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "two")
    client_id = await _client(setup, user)

    first = await setup.deals.create_deal(
        user.id,
        client_id=client_id,
        title="Menu Profit",
        price_net=Decimal("3900"),
        status=DealStatus.WON,
    )
    second = await setup.deals.create_deal(
        user.id, client_id=client_id, title="Business Focus", price_net=Decimal("500")
    )
    assert first.deal.closed_at is not None
    assert second.deal.status == DealStatus.OPEN

    await setup.deals.add_manual_payment(
        user.id, first.deal.id, amount_gross=Decimal("1180"), paid_at=DAY
    )
    partial = await setup.deals.get_deal(user.id, first.deal.id)
    assert partial.totals.collected_net == Decimal("1000.00")
    assert partial.totals.balance_net == Decimal("2900.00")

    credited = await setup.deals.add_credit(user.id, first.deal.id, Decimal("400"), DAY, "הנחה")
    assert credited.totals.credited_net == Decimal("400.00")
    assert credited.totals.value_net == Decimal("3500.00")
    assert credited.totals.balance_net == Decimal("2500.00")
    with pytest.raises(ConflictError):
        await setup.deals.add_credit(user.id, first.deal.id, Decimal("9999"), DAY, None)

    untouched = await setup.deals.get_deal(user.id, second.deal.id)
    assert untouched.totals.collected_net == Decimal("0.00")
    page = await setup.deals.list_deals(user.id, DealFilter(client_id=client_id), 50, 0)
    assert page.total == 2


async def test_cancelled_payment_stops_counting_and_keeps_history(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "arch")
    client_id = await _client(setup, user)
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("1000"), status=DealStatus.WON
    )
    first = await setup.deals.add_manual_payment(
        user.id, deal.deal.id, amount_gross=Decimal("590"), paid_at=DAY, document_number="20017"
    )
    await setup.deals.add_manual_payment(
        user.id, deal.deal.id, amount_gross=Decimal("590"), paid_at=DAY, reference="כפול בטעות"
    )
    assert first.kind == PaymentLinkKind.RECEIPT and first.document_number == "20017"
    assert first.amount_net == Decimal("500.00")
    twice = await setup.deals.get_deal(user.id, deal.deal.id)
    assert twice.totals.collected_net == Decimal("1000.00")

    duplicate = next(link for link in twice.links if link.reference == "כפול בטעות")
    await setup.deals.archive_link(user.id, duplicate.id)
    fixed = await setup.deals.get_deal(user.id, deal.deal.id)
    assert fixed.totals.collected_net == Decimal("500.00")
    assert fixed.totals.balance_net == Decimal("500.00")
    assert len(fixed.links) == 2  # kept for history

    with pytest.raises(ValidationError):
        await setup.deals.add_manual_payment(
            user.id, deal.deal.id, amount_gross=Decimal("0"), paid_at=DAY
        )


async def test_deal_without_attribution_and_won_deal_from_lead(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "attr")
    client_id = await _client(setup, user)

    plain = await setup.deals.create_deal(
        user.id, client_id=client_id, title="הפניה ישירה", price_net=Decimal("700")
    )
    assert plain.deal.source is None and plain.deal.campaign_id is None

    program = await setup.crm.create_program(user.id, name="G60", start_date=DAY)
    lead = (
        await setup.crm.create_lead(
            user.id, name="דנה", source=LeadSource.PAID, program_id=program.id
        )
    ).lead
    with pytest.raises(ValidationError):
        await setup.deals.create_deal(user.id, lead_id=lead.id, price_net=Decimal("100"))
    await setup.crm.link_client(user.id, lead.id, client_id)

    won = await setup.deals.create_deal(
        user.id, lead_id=lead.id, price_net=Decimal("3900"), status=DealStatus.WON
    )
    assert won.deal.client_id == client_id
    assert won.deal.source == LeadSource.PAID
    assert won.deal.program_id == program.id
    assert won.deal.vat_rate == program.vat_rate
    detail = await setup.crm.get_lead(user.id, lead.id)
    assert detail.lead.status == LeadStatus.WON
    assert detail.status_changes[-1].note == "עסקה נסגרה"

    # A second won deal for the same lead doesn't add another status change.
    await setup.deals.create_deal(
        user.id, lead_id=lead.id, price_net=Decimal("500"), status=DealStatus.WON
    )
    assert len((await setup.crm.get_lead(user.id, lead.id)).status_changes) == len(
        detail.status_changes
    )


async def test_catalog_defaults_are_idempotent_and_price_follows_months(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "cat")
    client_id = await _client(setup, user)
    services = await setup.deals.load_default_services(user.id)
    assert len(services) == 5
    cash_flow = next(s for s in services if s.code == "cash_flow_control")
    await setup.deals.update_service(user.id, cash_flow.id, list_price_net=Decimal("2000"))
    again = await setup.deals.load_default_services(user.id)
    assert len(again) == 5
    assert next(s for s in again if s.code == "cash_flow_control").list_price_net == Decimal(
        "2000.00"
    )

    deal = await setup.deals.create_deal(user.id, client_id=client_id, service_id=cash_flow.id)
    assert deal.deal.title == "Cash Flow Control"
    assert deal.deal.price_net == Decimal("4000.00")  # 2 trial months
    launch = next(s for s in again if s.code == "launch_360")
    with pytest.raises(ValidationError):
        await setup.deals.create_deal(user.id, client_id=client_id, service_id=launch.id)
    custom = await setup.deals.create_deal(
        user.id, client_id=client_id, service_id=launch.id, price_net=Decimal("25000")
    )
    assert custom.deal.price_net == Decimal("25000.00")


async def test_costs_schedule_cancel_and_profit(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "cost")
    client_id = await _client(setup, user)
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("3900")
    )
    assert deal.totals.profit_net is None  # no costs yet: no profit shown

    hours = await setup.deals.add_cost(
        user.id, deal.deal.id, DealCostKind.HOURS, hours=Decimal("6")
    )
    assert hours.hourly_value == Decimal("250") and hours.amount_net == Decimal("1500.00")
    await setup.deals.add_cost(
        user.id, deal.deal.id, DealCostKind.EXPENSE, amount_net=Decimal("200")
    )
    with_costs = await setup.deals.get_deal(user.id, deal.deal.id)
    assert with_costs.totals.costs_net == Decimal("1700.00")
    assert with_costs.totals.profit_net == Decimal("2200.00")
    await setup.deals.delete_cost(user.id, deal.deal.id, hours.id)

    scheduled = await setup.deals.set_schedule(
        user.id,
        deal.deal.id,
        [(date(2027, 1, 10), Decimal("1950"), "2/2"), (date(2026, 12, 20), Decimal("1950"), "1/2")],
    )
    assert [s.description for s in scheduled.schedule] == ["1/2", "2/2"]
    assert scheduled.totals.scheduled_net == Decimal("3900.00")

    with pytest.raises(ValidationError):
        await setup.deals.cancel_deal(user.id, deal.deal.id, "  ")
    cancelled = await setup.deals.cancel_deal(user.id, deal.deal.id, "הלקוח חזר בו")
    assert cancelled.deal.status == DealStatus.CANCELLED
    with pytest.raises(ConflictError):
        await setup.deals.set_status(user.id, deal.deal.id, DealStatus.WON)


async def test_client_with_deal_cannot_be_deleted(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "del")
    with_deal = await _client(setup, user, "עם עסקה")
    without = await _client(setup, user, "בלי עסקה")
    await setup.deals.create_deal(user.id, client_id=with_deal, title="x", price_net=Decimal("1"))

    with pytest.raises(ConflictError):
        await setup.clients.delete(with_deal)
    await setup.clients.delete(without)
    assert await setup.clients.get(with_deal) is not None
    assert await setup.clients.get(without) is None


async def test_other_users_are_isolated(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "iso")
    other = await _user(db_session, "iso-other")
    client_id = await _client(setup, user, "קפה דנה")
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("1000"), status=DealStatus.WON
    )

    with pytest.raises(NotFoundError):
        await setup.deals.get_deal(other.id, deal.deal.id)
    with pytest.raises(NotFoundError):
        await setup.deals.add_manual_payment(
            other.id, deal.deal.id, amount_gross=Decimal("1"), paid_at=DAY
        )
    with pytest.raises(NotFoundError):
        await setup.deals.create_deal(
            other.id, client_id=client_id, title="x", price_net=Decimal("1")
        )
    assert (await setup.deals.list_deals(other.id, DealFilter(), 50, 0)).total == 0
