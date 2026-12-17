"""GROWTH stage 3 over HTTP: targets with history, expenses, payment and
the budget summary."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.conftest import requires_postgres
from tests.integration.test_growth_api import _committed_user, make_client  # noqa: F401

pytestmark = requires_postgres

_BASE = "/api/v1/growth"


async def test_budget_flow_over_http(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    user = await _committed_user(db_session, "budget")
    http: TestClient = make_client(user)

    program = http.post(f"{_BASE}/programs", json={"name": "GROWTH 60", "start_date": "2027-01-01"})
    assert program.status_code == 201, program.text
    program_id = program.json()["id"]

    empty = http.get(f"{_BASE}/programs/{program_id}/targets")
    assert empty.status_code == 200 and empty.json() == {"version": 0, "entries": []}

    targets = http.post(
        f"{_BASE}/programs/{program_id}/targets",
        json={
            "note": "יעדים מאושרים",
            "targets": [
                {"metric": "deal_value_net", "period": "program", "target_value": "36000"},
                {"metric": "budget_media_net", "period": "month_1", "target_value": "3000"},
            ],
        },
    )
    assert targets.status_code == 200, targets.text
    assert targets.json()["version"] == 1

    bad = http.post(
        f"{_BASE}/programs/{program_id}/targets",
        json={"targets": [{"metric": "leads", "period": "week_1", "target_value": "5"}]},
    )
    assert bad.status_code == 422

    expense = http.post(
        f"{_BASE}/expenses",
        json={
            "program_id": program_id,
            "expense_type": "media",
            "period_start": "2027-01-01",
            "period_end": "2027-01-30",
            "amount_net": "3500",
            "charge_date": "2027-01-05",
        },
    )
    assert expense.status_code == 201, expense.text
    body = expense.json()
    assert body["vat_amount"] == "630.00" and body["amount_gross"] == "4130.00"
    assert body["payment_status"] == "unpaid"

    paid = http.patch(
        f"{_BASE}/expenses/{body['id']}",
        json={"paid_amount": "4130", "paid_date": "2027-01-05"},
    )
    assert paid.status_code == 200 and paid.json()["payment_status"] == "paid"

    summary = http.get(f"{_BASE}/programs/{program_id}/budget")
    assert summary.status_code == 200, summary.text
    month_1 = next(w for w in summary.json()["windows"] if w["period"] == "month_1")
    assert month_1["over_budget"] is True
    assert month_1["lines"][0]["utilization"] == "1.1667"
    assert summary.json()["commitments"]["paid_gross"] == "4130.00"

    listed = http.get(f"{_BASE}/expenses", params={"program_id": program_id})
    assert listed.status_code == 200 and listed.json()["total"] == 1

    archived = http.post(f"{_BASE}/expenses/{body['id']}/archive", json={"archived": True})
    assert archived.status_code == 200 and archived.json()["archived_at"] is not None
    assert http.get(f"{_BASE}/expenses", params={"program_id": program_id}).json()["total"] == 0

    history = http.get(f"{_BASE}/programs/{program_id}/targets/history")
    assert history.status_code == 200 and history.json()[0]["note"] == "יעדים מאושרים"
