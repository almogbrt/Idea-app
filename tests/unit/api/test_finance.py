from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from app.application.use_cases.cash_flow import CashFlowUseCase
from app.core.container import RequestScopedServices
from app.domain.entities import (
    CashFlowForecast,
    CashFlowForecastMonth,
    CashFlowHighlight,
    CashFlowSnapshot,
    User,
)
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from tests.conftest import (
    FakeCashFlowForecastPort,
    FakeCashFlowPort,
)

_USER = User(
    id=uuid.uuid4(),
    google_sub="sub-finance",
    email="owner@example.com",
    name="Owner",
    created_at=datetime.now(UTC),
)


def _install_scope(client: TestClient) -> dict[str, object]:
    cash_flow_port = FakeCashFlowPort()
    forecast_port = FakeCashFlowForecastPort()

    scope = RequestScopedServices(
        orchestrator=None,  # type: ignore[arg-type]
        manage_conversation=None,  # type: ignore[arg-type]
        authenticate_user=None,  # type: ignore[arg-type]
        manage_clients=None,  # type: ignore[arg-type]
        manage_projects=None,  # type: ignore[arg-type]
        manage_tasks=None,  # type: ignore[arg-type]
        manage_thoughts=None,  # type: ignore[arg-type]
        manage_whatsapp_messages=None,  # type: ignore[arg-type]
        dashboard_summary=None,  # type: ignore[arg-type]
        list_activity=None,  # type: ignore[arg-type]
        manage_notifications=None,  # type: ignore[arg-type]
        check_reminders=None,  # type: ignore[arg-type]
        send_daily_review=None,  # type: ignore[arg-type]
        manage_calendar=None,  # type: ignore[arg-type]
        manage_email=None,  # type: ignore[arg-type]
        manage_files=None,  # type: ignore[arg-type]
        manage_goals=None,  # type: ignore[arg-type]
        manage_daily_plan=None,  # type: ignore[arg-type]
        manage_focus_sessions=None,  # type: ignore[arg-type]
        daily_plan_metrics=None,  # type: ignore[arg-type]
        cash_flow=CashFlowUseCase(cash_flow_port, forecast_port),
    )
    client.app.dependency_overrides[get_current_user] = lambda: _USER
    client.app.dependency_overrides[get_request_scope] = lambda: scope
    return {
        "cash_flow_port": cash_flow_port,
        "forecast_port": forecast_port,
    }


def test_cash_flow_returns_null_when_not_configured(client: TestClient) -> None:
    _install_scope(client)

    response = client.get("/api/v1/finance/cash-flow")

    assert response.status_code == 200
    assert response.json() is None


def test_cash_flow_returns_snapshot_when_available(client: TestClient) -> None:
    resources = _install_scope(client)
    cash_flow_port: FakeCashFlowPort = resources["cash_flow_port"]  # type: ignore[assignment]
    cash_flow_port.snapshot = CashFlowSnapshot(
        current_balance=-23622.0,
        fixed_expenses_this_month=-2510.0,
        dues_this_month=-4617.46,
        projected_end_of_month_balance=-30201.0,
        fetched_at=datetime.now(UTC),
    )

    response = client.get("/api/v1/finance/cash-flow")

    assert response.status_code == 200
    body = response.json()
    assert body["current_balance"] == -23622.0
    assert body["dues_this_month"] == -4617.46


def _month(month: str, balance: float) -> CashFlowForecastMonth:
    return CashFlowForecastMonth(
        month=month, opening_balance=0.0, total_receipts=100.0, total_payments=50.0,
        net_flow=50.0, projected_balance=balance, breakeven_income=10.0,
        credit_margin=None, collections=None,
    )


def test_forecast_returns_null_when_not_configured(client: TestClient) -> None:
    _install_scope(client)

    response = client.get("/api/v1/finance/cash-flow/forecast")

    assert response.status_code == 200
    assert response.json() is None


def test_forecast_returns_months_highlights_and_warnings(client: TestClient) -> None:
    resources = _install_scope(client)
    forecast_port: FakeCashFlowForecastPort = resources["forecast_port"]  # type: ignore[assignment]
    forecast_port.forecast = CashFlowForecast(
        title="תזרים IDEA 2027",
        months=[_month("01/2027", 29130), _month("03/2027", -2749), _month("12/2027", -147815)],
        highlights=[CashFlowHighlight(label="חודש חזרה אפשרי", value="11/2028")],
        fetched_at=datetime.now(UTC),
        sheet_url="https://docs.google.com/spreadsheets/d/x/edit",
    )

    body = client.get("/api/v1/finance/cash-flow/forecast").json()
    assert body["sheet_url"] == "https://docs.google.com/spreadsheets/d/x/edit"

    assert body["title"] == "תזרים IDEA 2027"
    assert [m["month"] for m in body["months"]] == ["01/2027", "03/2027", "12/2027"]
    assert body["first_negative_month"] == "03/2027"
    assert body["lowest_balance_month"] == "12/2027"
    assert body["lowest_balance"] == -147815
    assert body["highlights"] == [{"label": "חודש חזרה אפשרי", "value": "11/2028"}]


def test_daily_cash_flow_null_when_not_set_up(client: TestClient) -> None:
    _install_scope(client)
    response = client.get("/api/v1/finance/cash-flow/daily?today=2026-12-12")
    assert response.status_code == 200
    assert response.json() is None


def test_daily_cash_flow_uses_browser_date_and_summarizes(client: TestClient) -> None:
    from datetime import date as _date

    from app.domain.entities import DailyCashFlow, DailyCashFlowDay, DailyCashFlowEvent

    resources = _install_scope(client)
    forecast_port: FakeCashFlowForecastPort = resources["forecast_port"]  # type: ignore[assignment]
    late = DailyCashFlowEvent(_date(2026, 12, 10), "עבד · ליווי", 15340, "income")
    charge = DailyCashFlowEvent(_date(2026, 12, 13), "פרסום", -3000, "expense")
    forecast_port.daily = DailyCashFlow(
        opening_balance=1000,
        balance_date=_date(2026, 12, 10),
        balance_entered=True,
        days=[
            DailyCashFlowDay(_date(2026, 12, 12), 0, 0, 1000, []),
            DailyCashFlowDay(_date(2026, 12, 13), 0, 3000, -2000, [charge]),
        ],
        overdue=[late],
        fetched_at=datetime(2026, 12, 12, tzinfo=UTC),
    )

    body = client.get("/api/v1/finance/cash-flow/daily?today=2026-12-12").json()

    assert forecast_port.daily_requested_for == _date(2026, 12, 12)
    assert body["first_negative_day"] == "2026-12-13"
    assert body["lowest_balance"] == -2000
    assert body["overdue_total"] == 15340
    assert body["days"][1]["events"][0]["description"] == "פרסום"
