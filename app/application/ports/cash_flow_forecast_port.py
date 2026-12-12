from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import date

from app.domain.entities import CashFlowForecast, DailyCashFlow


class CashFlowForecastPort(ABC):
    """Read-only monthly projection from the user's annual cash-flow plan
    Google Sheet, for the dashboard finance section."""

    @abstractmethod
    async def get_forecast(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        """`None` means not configured, or the monthly tab wasn't found."""
        raise NotImplementedError

    async def get_daily(
        self, user_id: uuid.UUID, today: date, horizon_days: int = 14
    ) -> DailyCashFlow | None:
        """Day-by-day projection for `today` .. `today + horizon_days`.
        `None` means the daily tab isn't set up."""
        return None
