"""GROWTH stage 3: marketing expenses, campaign and program budgets, and
versioned targets.

Expenses are entered by hand (no Meta / Google import). They are archived,
never deleted, because they are financial history. Budgets and targets are
not hard-coded anywhere: they live in `growth_targets` and every change
writes a new version. Nothing here ever raises a budget on its own.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.application.ports.growth_budget_repository import GrowthBudgetRepositoryPort
from app.application.ports.growth_repository import GrowthRepositoryPort
from app.core.exceptions import NotFoundError, ValidationError
from app.domain.growth import GrowthProgram
from app.domain.growth_budget import (
    BudgetSummary,
    CampaignBudget,
    CurrentTargets,
    ExpenseFilter,
    ExpensePage,
    MarketingExpense,
    TargetMetric,
    TargetVersion,
    budget_window,
    commitments,
    current_targets,
    is_valid_period,
    program_windows,
    ratio,
    target_history,
)
from app.domain.growth_deals import money

UPCOMING_DAYS_SETTING = "upcoming_commitment_days"
_DEFAULT_UPCOMING_DAYS = 7


def _today() -> date:
    return datetime.now(UTC).date()


class GrowthBudgetUseCase:
    def __init__(self, budget: GrowthBudgetRepositoryPort, growth: GrowthRepositoryPort) -> None:
        self._budget = budget
        self._growth = growth

    # --- expenses -----------------------------------------------------------
    async def create_expense(
        self, user_id: uuid.UUID, program_id: uuid.UUID, **fields: Any
    ) -> MarketingExpense:
        program = await self._program(user_id, program_id)
        await self._check_campaign(user_id, program_id, fields.get("campaign_id"))
        if fields.get("period_end") is None:
            fields["period_end"] = fields["period_start"]
        if fields.get("vat_amount") is None:
            fields["vat_amount"] = money(fields["amount_net"] * program.vat_rate)
        if fields.get("paid_amount") is not None and fields.get("paid_date") is None:
            fields["paid_date"] = _today()
        self._check_expense(fields)
        return await self._budget.create_expense(user_id, program_id=program_id, **fields)

    async def get_expense(self, user_id: uuid.UUID, expense_id: uuid.UUID) -> MarketingExpense:
        expense = await self._budget.get_expense(user_id, expense_id)
        if expense is None:
            raise NotFoundError("ההוצאה לא נמצאה.", details={"id": str(expense_id)})
        return expense

    async def update_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID, **fields: Any
    ) -> MarketingExpense:
        expense = await self.get_expense(user_id, expense_id)
        if "campaign_id" in fields:
            await self._check_campaign(user_id, expense.program_id, fields["campaign_id"])
        if (
            fields.get("paid_amount") is not None
            and fields.get("paid_date") is None
            and expense.paid_date is None
        ):
            fields["paid_date"] = _today()
        merged = {
            "period_start": expense.period_start,
            "period_end": expense.period_end,
            "amount_net": expense.amount_net,
            "vat_amount": expense.vat_amount,
            "paid_amount": expense.paid_amount,
            "paid_date": expense.paid_date,
        } | fields
        self._check_expense(merged)
        return await self._budget.update_expense(user_id, expense_id, **fields)

    async def archive_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID, archived: bool = True
    ) -> MarketingExpense:
        await self.get_expense(user_id, expense_id)
        return await self._budget.update_expense(
            user_id, expense_id, archived_at=datetime.now(UTC) if archived else None
        )

    async def list_expenses(
        self,
        user_id: uuid.UUID,
        expense_filter: ExpenseFilter,
        limit: int,
        offset: int,
    ) -> ExpensePage:
        items = await self._budget.list_expenses(user_id, expense_filter)
        if expense_filter.payment_status is not None:
            items = [e for e in items if e.payment_status is expense_filter.payment_status]
        return ExpensePage(items=items[offset : offset + limit], total=len(items))

    # --- budget -------------------------------------------------------------
    async def budget_summary(
        self, user_id: uuid.UUID, program_id: uuid.UUID, today: date | None = None
    ) -> BudgetSummary:
        program = await self._program(user_id, program_id)
        today = today or _today()
        expenses = await self._budget.list_expenses(user_id, ExpenseFilter(program_id=program_id))
        targets = current_targets(await self._budget.list_targets(user_id, program_id))

        spent_by_campaign: dict[uuid.UUID, Decimal] = {}
        for e in expenses:
            if e.campaign_id is not None:
                spent_by_campaign[e.campaign_id] = (
                    spent_by_campaign.get(e.campaign_id, Decimal(0)) + e.amount_net
                )
        campaign_rows = []
        for campaign in await self._growth.list_campaigns(user_id, program_id=program_id):
            spent = money(spent_by_campaign.pop(campaign.id, Decimal(0)))
            planned = campaign.planned_budget_net
            campaign_rows.append(
                CampaignBudget(
                    campaign_id=campaign.id,
                    name=campaign.name,
                    planned_budget_net=planned,
                    spent_net=spent,
                    utilization=ratio(spent, planned),
                    over_budget=planned is not None and spent > planned,
                )
            )

        return BudgetSummary(
            program_id=program_id,
            targets_version=targets.version,
            windows=[budget_window(w, expenses, targets) for w in program_windows(program)],
            campaigns=campaign_rows,
            commitments=commitments(expenses, today, _upcoming_days(program)),
        )

    # --- targets ------------------------------------------------------------
    async def get_targets(self, user_id: uuid.UUID, program_id: uuid.UUID) -> CurrentTargets:
        await self._program(user_id, program_id)
        return current_targets(await self._budget.list_targets(user_id, program_id))

    async def set_targets(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        cells: list[tuple[TargetMetric, str, Decimal | None]],
        note: str | None = None,
    ) -> CurrentTargets:
        """Write a new version holding only the cells that change. A `None`
        value clears a cell; values equal to the current ones are skipped."""
        program = await self._program(user_id, program_id)
        current = current_targets(await self._budget.list_targets(user_id, program_id))
        seen: set[tuple[TargetMetric, str]] = set()
        changed: list[tuple[TargetMetric, str, Decimal | None]] = []
        for metric, period, value in cells:
            if not is_valid_period(period, program):
                raise ValidationError(f"תקופה לא תקינה: {period}")
            if (metric, period) in seen:
                raise ValidationError("אותו יעד הופיע פעמיים באותו עדכון.")
            seen.add((metric, period))
            if value is not None and value < 0:
                raise ValidationError("יעד לא יכול להיות שלילי.")
            if current.value(metric, period) != value:
                changed.append((metric, period, value))
        if changed:
            await self._budget.add_target_version(user_id, program_id, changed, note)
        return current_targets(await self._budget.list_targets(user_id, program_id))

    async def target_history(
        self, user_id: uuid.UUID, program_id: uuid.UUID
    ) -> list[TargetVersion]:
        await self._program(user_id, program_id)
        return target_history(await self._budget.list_targets(user_id, program_id))

    # --- helpers ------------------------------------------------------------
    async def _program(self, user_id: uuid.UUID, program_id: uuid.UUID) -> GrowthProgram:
        program = await self._growth.get_program(user_id, program_id)
        if program is None:
            raise NotFoundError("התוכנית לא נמצאה.", details={"id": str(program_id)})
        return program

    async def _check_campaign(
        self, user_id: uuid.UUID, program_id: uuid.UUID, campaign_id: uuid.UUID | None
    ) -> None:
        if campaign_id is None:
            return
        campaign = await self._growth.get_campaign(user_id, campaign_id)
        if campaign is None:
            raise NotFoundError("הקמפיין לא נמצא.", details={"id": str(campaign_id)})
        if campaign.program_id is not None and campaign.program_id != program_id:
            raise ValidationError("הקמפיין שייך לתוכנית אחרת.")

    @staticmethod
    def _check_expense(fields: dict[str, Any]) -> None:
        if fields["period_end"] < fields["period_start"]:
            raise ValidationError("סוף התקופה לפני תחילתה.")
        paid = fields.get("paid_amount")
        if fields.get("paid_date") is not None and paid is None:
            raise ValidationError("הוזן תאריך תשלום בלי סכום ששולם.")
        if paid is not None and paid > fields["amount_net"] + fields["vat_amount"]:
            raise ValidationError("הסכום ששולם גבוה מסכום החיוב כולל מע״מ.")


def _upcoming_days(program: GrowthProgram) -> int:
    value = program.settings.get(UPCOMING_DAYS_SETTING)
    if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 90:
        return value
    return _DEFAULT_UPCOMING_DAYS
