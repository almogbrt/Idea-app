from __future__ import annotations

import uuid
from datetime import date

from app.application.ports.cash_flow_forecast_port import CashFlowForecastPort
from app.application.ports.cash_flow_port import CashFlowPort
from app.domain.entities import CashFlowForecast, CashFlowSnapshot, DailyCashFlow


class CashFlowUseCase:
    def __init__(
        self,
        cash_flow_port: CashFlowPort,
        forecast_port: CashFlowForecastPort | None = None,
    ) -> None:
        self._port = cash_flow_port
        self._forecast_port = forecast_port

    async def get_snapshot(self, user_id: uuid.UUID) -> CashFlowSnapshot | None:
        return await self._port.get_snapshot(user_id)

    async def get_forecast(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        if self._forecast_port is None:
            return None
        return await self._forecast_port.get_forecast(user_id)

    async def get_daily(
        self, user_id: uuid.UUID, today: date, horizon_days: int = 14
    ) -> DailyCashFlow | None:
        if self._forecast_port is None:
            return None
        return await self._forecast_port.get_daily(user_id, today, horizon_days)
