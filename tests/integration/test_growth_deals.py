"""GROWTH stage 2 (deals, catalog, collection) against a real Postgres.

Covers the spec's acceptance cases for this stage: two deals for one
client, partial payment, credit, a duplicated external payment, a deal with
no attribution, receipt vs. invoice, manual entry reconciled with Green
Invoice without double counting, and deleting a client that has a deal.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.finance_overview import FinanceOverviewUseCase
from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.application.use_cases.growth_deals import GrowthDealsUseCase
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.domain.entities import IncomeRecord, User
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
from tests.conftest import FakeCache, FakeGreenInvoicePort, FakeIncomeClientLinkRepository
from tests.integration.conftest import requires_postgres

pytestmark = requires_postgres

DAY = date(2026, 12, 10)


class _Setup:
    def __init__(self, session: AsyncSession) -> None:
        self.green_invoice = FakeGreenInvoicePort()
        clients = SqlAlchemyClientRepository(session)
        projects = SqlAlchemyProjectRepository(session)
        growth = SqlAlchemyGrowthRepository(session)
        self.clients = clients
        self.crm = GrowthCrmUseCase(growth, clients, projects, None)
        self.deals = GrowthDealsUseCase(
            SqlAlchemyGrowthDealsRepository(session),
            growth,
            self.crm,
            clients,
            projects,
            FinanceOverviewUseCase(
                self.green_invoice, clients, FakeCache(), FakeIncomeClientLinkRepository()
            ),
        )

    def document(
        self,
        doc_id: str,
        amount: float,
        doc_type: int,
        client_name: str = "קפה דנה",
        number: str = "1001",
    ) -> None:
        self.green_invoice.income.append(
            IncomeRecord(
                id=doc_id,
                date=DAY.isoformat(),
                amount=amount,
                currency="ILS",
                client_name=client_name,
                description=None,
                status="1",
                document_type=doc_type,
                document_number=number,
            )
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


async def test_invoice_is_not_collection_and_receipt_is(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "inv")
    client_id = await _client(setup, user)
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("1000"), status=DealStatus.WON
    )
    setup.document("inv-1", 1180.0, 305)
    setup.document("rcp-1", 1180.0, 400, number="2001")

    invoice = await setup.deals.link_document(user.id, deal.deal.id, "inv-1", DAY)
    assert invoice.kind == PaymentLinkKind.INVOICE_REF
    after_invoice = await setup.deals.get_deal(user.id, deal.deal.id)
    assert after_invoice.totals.collected_net == Decimal("0.00")

    receipt = await setup.deals.link_document(user.id, deal.deal.id, "rcp-1", DAY)
    assert receipt.kind == PaymentLinkKind.RECEIPT
    assert receipt.amount_net == Decimal("1000.00")
    assert receipt.document_number == "2001"
    after_receipt = await setup.deals.get_deal(user.id, deal.deal.id)
    assert after_receipt.totals.collected_net == Decimal("1000.00")
    assert after_receipt.totals.balance_net == Decimal("0.00")


async def test_duplicate_external_payment_is_blocked_and_split_is_capped(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "dupay")
    client_id = await _client(setup, user)
    a = await setup.deals.create_deal(
        user.id, client_id=client_id, title="a", price_net=Decimal("500")
    )
    b = await setup.deals.create_deal(
        user.id, client_id=client_id, title="b", price_net=Decimal("500")
    )
    setup.document("rcp-9", 1180.0, 320)

    await setup.deals.link_document(user.id, a.deal.id, "rcp-9", DAY, amount_gross=Decimal("590"))
    with pytest.raises(ConflictError):
        await setup.deals.link_document(user.id, a.deal.id, "rcp-9", DAY)
    with pytest.raises(ConflictError):
        await setup.deals.link_document(
            user.id, b.deal.id, "rcp-9", DAY, amount_gross=Decimal("600")
        )
    rest = await setup.deals.link_document(user.id, b.deal.id, "rcp-9", DAY)
    assert rest.amount_gross == Decimal("590.00")

    candidates = await setup.deals.payment_candidates(user.id, DAY, DAY)
    assert candidates == []
    everything = await setup.deals.payment_candidates(user.id, DAY, DAY, only_unallocated=False)
    assert everything[0].remaining_gross == Decimal("0.00")

    # Unlinking frees the amount again, and relinking restores the same row.
    await setup.deals.archive_link(user.id, rest.id)
    again = await setup.deals.link_document(user.id, b.deal.id, "rcp-9", DAY)
    assert again.id == rest.id
    assert again.archived_at is None


async def test_manual_payment_reconciled_with_green_invoice_counts_once(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "rec")
    client_id = await _client(setup, user)
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("1000"), status=DealStatus.WON
    )
    manual = await setup.deals.add_manual_payment(
        user.id, deal.deal.id, amount_gross=Decimal("1180"), paid_at=DAY, reference="העברה"
    )
    setup.document("rcp-2", 1180.0, 400)
    receipt = await setup.deals.link_document(user.id, deal.deal.id, "rcp-2", DAY)

    before = await setup.deals.get_deal(user.id, deal.deal.id)
    assert before.totals.collected_net == Decimal("2000.00")  # not reconciled yet

    await setup.deals.reconcile(user.id, manual.id, receipt.id)
    after = await setup.deals.get_deal(user.id, deal.deal.id)
    assert after.totals.collected_net == Decimal("1000.00")

    with pytest.raises(ValidationError):
        await setup.deals.reconcile(user.id, receipt.id, manual.id)

    await setup.deals.archive_link(user.id, receipt.id)
    unlinked = await setup.deals.get_deal(user.id, deal.deal.id)
    assert unlinked.totals.collected_net == Decimal("1000.00")  # the manual entry counts again
    restored_manual = next(link for link in unlinked.links if link.id == manual.id)
    assert restored_manual.reconciled_with_id is None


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


async def test_candidates_suggest_deals_and_other_users_are_isolated(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "cand")
    other = await _user(db_session, "cand-other")
    client_id = await _client(setup, user, "קפה דנה")
    deal = await setup.deals.create_deal(
        user.id, client_id=client_id, title="x", price_net=Decimal("1000"), status=DealStatus.WON
    )
    setup.document("rcp-5", 590.0, 400, client_name="קפה דנה")
    setup.document("crd-5", -118.0, 330, client_name="לקוח אחר")

    candidates = await setup.deals.payment_candidates(user.id, DAY, DAY)
    by_id = {c.external_id: c for c in candidates}
    assert by_id["rcp-5"].suggested_deal_ids == [deal.deal.id]
    assert by_id["crd-5"].kind == PaymentLinkKind.CREDIT
    assert by_id["crd-5"].amount_gross == Decimal("118.00")
    only_client = await setup.deals.payment_candidates(user.id, DAY, DAY, client_id=client_id)
    assert [c.external_id for c in only_client] == ["rcp-5"]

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
