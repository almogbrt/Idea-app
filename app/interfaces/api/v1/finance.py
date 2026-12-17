"""Dashboard finance section — read-only cash flow from Almog's own Google
Sheets. Goes straight to `CashFlowUseCase`, bypassing the LLM tool-call loop
(same reasoning as `calendar.py`/`workspace.py`). The Green Invoice overview
was removed on 2026-12-17.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query

from app.core.container import RequestScopedServices
from app.domain.entities import (
    CashFlowForecast,
    CashFlowSnapshot,
    DailyCashFlow,
    DailyCashFlowEvent,
    User,
)
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.finance import (
    CashFlowForecastMonthView,
    CashFlowForecastView,
    CashFlowHighlightView,
    CashFlowSnapshotView,
    DailyCashFlowDayView,
    DailyCashFlowEventView,
    DailyCashFlowView,
)

router = APIRouter(prefix="/finance", tags=["finance"])


def _cash_flow_view(snapshot: CashFlowSnapshot) -> CashFlowSnapshotView:
    return CashFlowSnapshotView(
        current_balance=snapshot.current_balance,
        fixed_expenses_this_month=snapshot.fixed_expenses_this_month,
        dues_this_month=snapshot.dues_this_month,
        projected_end_of_month_balance=snapshot.projected_end_of_month_balance,
        fetched_at=snapshot.fetched_at,
    )


@router.get("/cash-flow", response_model=CashFlowSnapshotView | None)
async def get_cash_flow(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> CashFlowSnapshotView | None:
    snapshot = await scope.cash_flow.get_snapshot(user.id)
    return _cash_flow_view(snapshot) if snapshot else None


def _forecast_view(forecast: CashFlowForecast) -> CashFlowForecastView:
    lowest = forecast.lowest_balance_month()
    return CashFlowForecastView(
        title=forecast.title,
        months=[
            CashFlowForecastMonthView(
                month=m.month,
                opening_balance=m.opening_balance,
                total_receipts=m.total_receipts,
                total_payments=m.total_payments,
                net_flow=m.net_flow,
                projected_balance=m.projected_balance,
                breakeven_income=m.breakeven_income,
                credit_margin=m.credit_margin,
                collections=m.collections,
                owner_draw=m.owner_draw,
            )
            for m in forecast.months
        ],
        highlights=[
            CashFlowHighlightView(label=h.label, value=h.value) for h in forecast.highlights
        ],
        first_negative_month=forecast.first_negative_month(),
        lowest_balance_month=lowest.month if lowest else None,
        lowest_balance=lowest.projected_balance if lowest else None,
        fetched_at=forecast.fetched_at,
        sheet_url=forecast.sheet_url,
        stale=forecast.stale,
    )


@router.get("/cash-flow/forecast", response_model=CashFlowForecastView | None)
async def get_cash_flow_forecast(
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> CashFlowForecastView | None:
    """Monthly projection from the annual cash-flow plan sheet."""
    forecast = await scope.cash_flow.get_forecast(user.id)
    return _forecast_view(forecast) if forecast else None


def _event_view(event: DailyCashFlowEvent) -> DailyCashFlowEventView:
    return DailyCashFlowEventView(
        day=event.day, description=event.description, amount=event.amount, kind=event.kind
    )


def _daily_view(daily: DailyCashFlow) -> DailyCashFlowView:
    lowest = min(daily.days, key=lambda d: d.closing_balance) if daily.days else None
    return DailyCashFlowView(
        opening_balance=daily.opening_balance,
        balance_date=daily.balance_date,
        balance_entered=daily.balance_entered,
        days=[
            DailyCashFlowDayView(
                day=d.day,
                inflow=d.inflow,
                outflow=d.outflow,
                closing_balance=d.closing_balance,
                events=[_event_view(e) for e in d.events],
            )
            for d in daily.days
        ],
        overdue=[_event_view(e) for e in daily.overdue],
        overdue_total=sum(e.amount for e in daily.overdue),
        expected_income=sum(e.amount for d in daily.days for e in d.events if e.amount > 0),
        first_negative_day=daily.first_negative_day(),
        lowest_balance=lowest.closing_balance if lowest else None,
        lowest_balance_day=lowest.day if lowest else None,
        fetched_at=daily.fetched_at,
        sheet_url=daily.sheet_url,
        stale=daily.stale,
    )


@router.get("/cash-flow/daily", response_model=DailyCashFlowView | None)
async def get_daily_cash_flow(
    today: date | None = Query(
        default=None, description="The user's local date; the browser sends it."
    ),
    user: User = Depends(get_current_user),
    scope: RequestScopedServices = Depends(get_request_scope),
) -> DailyCashFlowView | None:
    """Today + 14 days, day by day: charges from the `תזרים יומי` tab and
    client payments from `מעקב הכנסות`."""
    daily = await scope.cash_flow.get_daily(user.id, today or datetime.now(UTC).date())
    return _daily_view(daily) if daily else None
