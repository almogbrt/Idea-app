from __future__ import annotations

import uuid
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.growth_budget_repository import GrowthBudgetRepositoryPort
from app.core.exceptions import NotFoundError
from app.domain.growth_budget import (
    ExpenseFilter,
    ExpenseType,
    MarketingExpense,
    TargetEntry,
    TargetMetric,
)
from app.infrastructure.db.models import GrowthTargetModel, MarketingExpenseModel


def _db_values(fields: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.value if isinstance(v, StrEnum) else v) for k, v in fields.items()}


class SqlAlchemyGrowthBudgetRepository(GrowthBudgetRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- marketing expenses -------------------------------------------------
    async def create_expense(self, user_id: uuid.UUID, **fields: Any) -> MarketingExpense:
        row = MarketingExpenseModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _expense(row)

    async def get_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID
    ) -> MarketingExpense | None:
        row = await self._session.get(MarketingExpenseModel, expense_id)
        if row is None or row.user_id != user_id:
            return None
        return _expense(row)

    async def update_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID, **fields: Any
    ) -> MarketingExpense:
        row = await self._session.get(MarketingExpenseModel, expense_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Expense not found", details={"id": str(expense_id)})
        for key, value in _db_values(fields).items():
            setattr(row, key, value)
        await self._session.flush()
        await self._session.refresh(row)
        return _expense(row)

    async def list_expenses(
        self, user_id: uuid.UUID, expense_filter: ExpenseFilter
    ) -> list[MarketingExpense]:
        m = MarketingExpenseModel
        stmt = select(m).where(m.user_id == user_id)
        if expense_filter.program_id is not None:
            stmt = stmt.where(m.program_id == expense_filter.program_id)
        if expense_filter.campaign_id is not None:
            stmt = stmt.where(m.campaign_id == expense_filter.campaign_id)
        if expense_filter.expense_type is not None:
            stmt = stmt.where(m.expense_type == expense_filter.expense_type.value)
        if not expense_filter.include_archived:
            stmt = stmt.where(m.archived_at.is_(None))
        stmt = stmt.order_by(m.period_start.desc(), m.created_at.desc())
        return [_expense(r) for r in (await self._session.scalars(stmt)).all()]

    # --- targets ------------------------------------------------------------
    async def list_targets(self, user_id: uuid.UUID, program_id: uuid.UUID) -> list[TargetEntry]:
        t = GrowthTargetModel
        stmt = (
            select(t)
            .where(t.user_id == user_id, t.program_id == program_id)
            .order_by(t.version, t.metric, t.period)
        )
        return [_target(r) for r in (await self._session.scalars(stmt)).all()]

    async def add_target_version(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        cells: list[tuple[TargetMetric, str, Decimal | None]],
        note: str | None,
    ) -> int:
        t = GrowthTargetModel
        current = await self._session.scalar(
            select(func.max(t.version)).where(t.user_id == user_id, t.program_id == program_id)
        )
        version = (current or 0) + 1
        for metric, period, value in cells:
            self._session.add(
                GrowthTargetModel(
                    user_id=user_id,
                    program_id=program_id,
                    metric=metric.value,
                    period=period,
                    target_value=value,
                    version=version,
                    note=note,
                )
            )
        await self._session.flush()
        return version


def _expense(row: MarketingExpenseModel) -> MarketingExpense:
    return MarketingExpense(
        id=row.id,
        user_id=row.user_id,
        program_id=row.program_id,
        expense_type=ExpenseType(row.expense_type),
        period_start=row.period_start,
        period_end=row.period_end,
        amount_net=Decimal(row.amount_net),
        vat_amount=Decimal(row.vat_amount),
        created_at=row.created_at,
        updated_at=row.updated_at,
        campaign_id=row.campaign_id,
        description=row.description,
        charge_date=row.charge_date,
        paid_date=row.paid_date,
        paid_amount=Decimal(row.paid_amount) if row.paid_amount is not None else None,
        reference=row.reference,
        external_ref=row.external_ref,
        archived_at=row.archived_at,
    )


def _target(row: GrowthTargetModel) -> TargetEntry:
    return TargetEntry(
        id=row.id,
        program_id=row.program_id,
        metric=TargetMetric(row.metric),
        period=row.period,
        target_value=Decimal(row.target_value) if row.target_value is not None else None,
        version=row.version,
        created_at=row.created_at,
        note=row.note,
    )
