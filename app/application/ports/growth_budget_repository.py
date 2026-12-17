from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from decimal import Decimal
from typing import Any

from app.domain.growth_budget import (
    ExpenseFilter,
    MarketingExpense,
    TargetEntry,
    TargetMetric,
)


class GrowthBudgetRepositoryPort(ABC):
    """Persistence for GROWTH stage 3. Every method is scoped to `user_id`;
    rows of another user behave as missing (None / NotFoundError)."""

    # --- marketing expenses -------------------------------------------------
    @abstractmethod
    async def create_expense(self, user_id: uuid.UUID, **fields: Any) -> MarketingExpense: ...

    @abstractmethod
    async def get_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID
    ) -> MarketingExpense | None: ...

    @abstractmethod
    async def update_expense(
        self, user_id: uuid.UUID, expense_id: uuid.UUID, **fields: Any
    ) -> MarketingExpense: ...

    @abstractmethod
    async def list_expenses(
        self, user_id: uuid.UUID, expense_filter: ExpenseFilter
    ) -> list[MarketingExpense]:
        """All matching expenses, newest service period first. Payment status
        is derived, so the use case pages after filtering on it."""

    # --- targets (append-only) ----------------------------------------------
    @abstractmethod
    async def list_targets(self, user_id: uuid.UUID, program_id: uuid.UUID) -> list[TargetEntry]:
        """Every row of every version."""

    @abstractmethod
    async def add_target_version(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID,
        cells: list[tuple[TargetMetric, str, Decimal | None]],
        note: str | None,
    ) -> int:
        """Write `cells` as the next version and return its number."""
