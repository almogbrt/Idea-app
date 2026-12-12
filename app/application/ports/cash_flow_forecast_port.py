from __future__ import annotations

import uuid
from abc import ABC, abstractmethod

from app.domain.entities import CashFlowForecast


class CashFlowForecastPort(ABC):
    """Read-only monthly projection from the user's annual cash-flow plan
    Google Sheet, for the dashboard finance section."""

    @abstractmethod
    async def get_forecast(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        """`None` means not configured, or the monthly tab wasn't found."""
        raise NotImplementedError
