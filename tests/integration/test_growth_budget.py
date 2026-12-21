"""GROWTH stage 3 (expenses, budgets, targets) against a real Postgres.

Covers the plan's acceptance cases: commitment vs payment, budget overrun,
target history, and no hard-coded targets or budgets.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.growth_budget import GrowthBudgetUseCase
from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.domain.entities import User
from app.domain.growth import CampaignChannel
from app.domain.growth_budget import (
    ExpenseFilter,
    ExpensePaymentStatus,
    ExpenseType,
    TargetMetric,
)
from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from app.infrastructure.db.repositories.growth_budget_repository import (
    SqlAlchemyGrowthBudgetRepository,
)
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.project_repository import SqlAlchemyProjectRepository
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from tests.integration.conftest import requires_postgres

pytestmark = requires_postgres

START = date(2027, 1, 1)


class _Setup:
    def __init__(self, session: AsyncSession) -> None:
        growth = SqlAlchemyGrowthRepository(session)
        self.crm = GrowthCrmUseCase(
            growth, SqlAlchemyClientRepository(session), SqlAlchemyProjectRepository(session), None
        )
        self.budget = GrowthBudgetUseCase(SqlAlchemyGrowthBudgetRepository(session), growth)


async def _user(session: AsyncSession, tag: str) -> User:
    return await SqlAlchemyUserRepository(session).create(
        f"sub-budget-{tag}-{uuid.uuid4()}", f"{tag}-{uuid.uuid4()}@example.com", "Owner"
    )


async def _program(setup: _Setup, user: User) -> uuid.UUID:
    return (await setup.crm.create_program(user.id, name="GROWTH 60", start_date=START)).id


async def test_no_targets_or_budgets_until_entered(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "empty")
    program_id = await _program(setup, user)

    targets = await setup.budget.get_targets(user.id, program_id)
    assert targets.version == 0 and targets.entries == []
    summary = await setup.budget.budget_summary(user.id, program_id, today=START)
    assert [w.period for w in summary.windows] == ["program", "month_1", "month_2"]
    assert all(w.total_budget_net is None and not w.over_budget for w in summary.windows)
    assert all(line.budget_net is None for w in summary.windows for line in w.lines)


async def test_target_history_is_append_only(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "targets")
    program_id = await _program(setup, user)

    first = await setup.budget.set_targets(
        user.id,
        program_id,
        [
            (TargetMetric.DEAL_VALUE_NET, "program", Decimal("36000")),
            (TargetMetric.COLLECTED_NET, "program", Decimal("28800")),
            (TargetMetric.LEADS, "program", Decimal("80")),
            (TargetMetric.DEAL_VALUE_NET, "month_1", Decimal("12000")),
        ],
        note="יעדים מאושרים",
    )
    assert first.version == 1 and len(first.entries) == 4

    # Unchanged cells are skipped; only the changed and cleared ones make v2.
    second = await setup.budget.set_targets(
        user.id,
        program_id,
        [
            (TargetMetric.DEAL_VALUE_NET, "program", Decimal("36000")),
            (TargetMetric.LEADS, "program", Decimal("100")),
            (TargetMetric.DEAL_VALUE_NET, "month_1", None),
        ],
        note="עדכון אחרי יום 14",
    )
    assert second.version == 2
    assert second.value(TargetMetric.LEADS, "program") == Decimal("100")
    assert second.value(TargetMetric.DEAL_VALUE_NET, "program") == Decimal("36000")
    assert second.value(TargetMetric.DEAL_VALUE_NET, "month_1") is None

    same = await setup.budget.set_targets(
        user.id, program_id, [(TargetMetric.LEADS, "program", Decimal("100"))]
    )
    assert same.version == 2

    history = await setup.budget.target_history(user.id, program_id)
    assert [v.version for v in history] == [2, 1]
    assert history[0].note == "עדכון אחרי יום 14" and len(history[0].entries) == 2
    assert {(e.metric, e.target_value) for e in history[1].entries} >= {
        (TargetMetric.LEADS, Decimal("80"))
    }

    with pytest.raises(ValidationError):
        await setup.budget.set_targets(
            user.id, program_id, [(TargetMetric.LEADS, "month_3", Decimal("1"))]
        )


async def test_commitment_vs_payment_and_budget_overrun(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "spend")
    program_id = await _program(setup, user)
    await setup.budget.set_targets(
        user.id,
        program_id,
        [
            (TargetMetric.BUDGET_MEDIA_NET, "month_1", Decimal("3000")),
            (TargetMetric.BUDGET_MANAGEMENT_NET, "month_1", Decimal("3000")),
            (TargetMetric.BUDGET_MEDIA_NET, "program", Decimal("6000")),
        ],
    )
    campaign = await setup.crm.create_campaign(
        user.id,
        program_id=program_id,
        name="Meta ינואר",
        channel=CampaignChannel.META,
        is_paid=True,
        planned_budget_net=Decimal("2500"),
    )

    management = await setup.budget.create_expense(
        user.id,
        program_id,
        expense_type=ExpenseType.MANAGEMENT,
        period_start=START,
        period_end=date(2027, 1, 30),
        amount_net=Decimal("3000"),
        charge_date=START,
        paid_amount=Decimal("3540"),
        paid_date=START,
    )
    assert management.vat_amount == Decimal("540.00")  # program VAT rate, not hard-coded
    assert management.payment_status is ExpensePaymentStatus.PAID

    media = await setup.budget.create_expense(
        user.id,
        program_id,
        campaign_id=campaign.id,
        expense_type=ExpenseType.MEDIA,
        period_start=START,
        period_end=date(2027, 1, 30),
        amount_net=Decimal("3300"),
        charge_date=date(2027, 1, 5),
    )
    assert media.payment_status is ExpensePaymentStatus.UNPAID

    summary = await setup.budget.budget_summary(user.id, program_id, today=date(2027, 1, 10))
    month_1 = next(w for w in summary.windows if w.period == "month_1")
    media_line = next(x for x in month_1.lines if x.expense_type is ExpenseType.MEDIA)
    assert media_line.over_budget and media_line.accrued_net == Decimal("3300.00")
    assert month_1.over_budget
    program_window = next(w for w in summary.windows if w.period == "program")
    assert not program_window.lines[0].over_budget  # 3300 of 6000

    c = summary.commitments
    assert c.committed_gross == Decimal("7434.00")
    assert c.paid_gross == Decimal("3540.00")
    assert c.unpaid_gross == Decimal("3894.00")
    assert [e.id for e in c.overdue] == [media.id]

    [campaign_row] = summary.campaigns
    assert campaign_row.spent_net == Decimal("3300.00") and campaign_row.over_budget
    assert campaign_row.utilization == Decimal("1.3200")

    # Paying it clears the overdue flag; the budget itself is never raised.
    await setup.budget.update_expense(user.id, media.id, paid_amount=Decimal("3894"))
    after = await setup.budget.budget_summary(user.id, program_id, today=date(2027, 1, 10))
    assert after.commitments.overdue == [] and after.commitments.unpaid_gross == Decimal("0.00")
    assert (await setup.budget.get_targets(user.id, program_id)).value(
        TargetMetric.BUDGET_MEDIA_NET, "month_1"
    ) == Decimal("3000")

    # Archiving keeps the row but takes it out of the totals.
    await setup.budget.archive_expense(user.id, media.id)
    archived = await setup.budget.budget_summary(user.id, program_id, today=date(2027, 1, 10))
    assert not next(w for w in archived.windows if w.period == "month_1").over_budget
    everything = await setup.budget.list_expenses(
        user.id, ExpenseFilter(program_id=program_id, include_archived=True), 50, 0
    )
    assert everything.total == 2


async def test_expense_validation(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "valid")
    program_id = await _program(setup, user)
    other_program = await _program(setup, user)
    foreign_campaign = await setup.crm.create_campaign(
        user.id, program_id=other_program, name="אחר", channel=CampaignChannel.GOOGLE
    )
    base = {
        "expense_type": ExpenseType.MEDIA,
        "period_start": START,
        "amount_net": Decimal("100"),
    }
    with pytest.raises(ValidationError):
        await setup.budget.create_expense(user.id, program_id, **base, period_end=date(2026, 12, 1))
    with pytest.raises(ValidationError):
        await setup.budget.create_expense(user.id, program_id, **base, paid_amount=Decimal("500"))
    with pytest.raises(ValidationError):
        await setup.budget.create_expense(
            user.id, program_id, **base, campaign_id=foreign_campaign.id
        )
    one_day = await setup.budget.create_expense(user.id, program_id, **base)
    assert one_day.period_end == START


async def test_other_users_cannot_see_expenses_or_targets(db_session: AsyncSession) -> None:
    setup = _Setup(db_session)
    owner = await _user(db_session, "owner")
    stranger = await _user(db_session, "stranger")
    program_id = await _program(setup, owner)
    expense = await setup.budget.create_expense(
        owner.id,
        program_id,
        expense_type=ExpenseType.TOOLS,
        period_start=START,
        amount_net=Decimal("50"),
    )
    with pytest.raises(NotFoundError):
        await setup.budget.get_expense(stranger.id, expense.id)
    with pytest.raises(NotFoundError):
        await setup.budget.get_targets(stranger.id, program_id)
    with pytest.raises(NotFoundError):
        await setup.budget.create_expense(
            stranger.id,
            program_id,
            expense_type=ExpenseType.TOOLS,
            period_start=START,
            amount_net=Decimal("1"),
        )
    page = await setup.budget.list_expenses(stranger.id, ExpenseFilter(), 50, 0)
    assert page.total == 0


async def test_program_with_only_archived_expenses_can_be_deleted(
    db_session: AsyncSession,
) -> None:
    setup = _Setup(db_session)
    user = await _user(db_session, "delarchived")
    program_id = await _program(setup, user)
    expense = await setup.budget.create_expense(
        user.id,
        program_id,
        expense_type=ExpenseType.MANAGEMENT,
        period_start=START,
        period_end=date(2027, 1, 30),
        amount_net=Decimal("1000"),
        charge_date=START,
    )

    with pytest.raises(ConflictError):  # an active expense still blocks
        await setup.crm.delete_program(user.id, program_id)

    await setup.budget.archive_expense(user.id, expense.id)
    await setup.crm.delete_program(user.id, program_id)

    assert await setup.crm.list_programs(user.id) == []
