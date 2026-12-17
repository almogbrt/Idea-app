"""GROWTH stage 4 over HTTP: dashboard, charts, weekly review lifecycle and
alert thresholds."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.integration.conftest import requires_postgres
from tests.integration.test_growth_api import _committed_user, make_client  # noqa: F401

pytestmark = requires_postgres

_BASE = "/api/v1/growth"


async def test_dashboard_and_review_over_http(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    user = await _committed_user(db_session, "kpis")
    http: TestClient = make_client(user)
    start = (datetime.now(UTC).date() - timedelta(days=10)).isoformat()

    program = http.post(f"{_BASE}/programs", json={"name": "GROWTH 60", "start_date": start})
    assert program.status_code == 201, program.text
    pid = program.json()["id"]

    empty = http.get(f"{_BASE}/programs/{pid}/kpis", params={"period": "program"})
    assert empty.status_code == 200, empty.text
    body = empty.json()
    assert body["kpis"]["leads"] == 0
    assert body["kpis"]["cpl"]["value"] is None and body["kpis"]["cpl"]["note"]
    assert body["days_elapsed"] == 11

    assert http.get(f"{_BASE}/programs/{pid}/kpis", params={"period": "week_1"}).status_code == 422
    charts = http.get(f"{_BASE}/programs/{pid}/charts", params={"source": "paid"})
    assert charts.status_code == 200 and len(charts.json()["cumulative"]) == 11

    review = http.post(f"{_BASE}/programs/{pid}/reviews", json={"week_of": start})
    assert review.status_code == 201, review.text
    rid = review.json()["id"]
    patched = http.patch(
        f"{_BASE}/reviews/{rid}",
        json={"conclusions": "שבוע ראשון", "decisions": [{"decision": "לבדוק מודעות"}]},
    )
    assert patched.status_code == 200 and patched.json()["decisions"][0]["owner"] is None
    final = http.post(f"{_BASE}/reviews/{rid}/finalize")
    assert final.status_code == 200 and final.json()["status"] == "final"
    assert http.patch(f"{_BASE}/reviews/{rid}", json={"conclusions": "x"}).status_code == 409
    listed = http.get(f"{_BASE}/programs/{pid}/reviews")
    assert listed.status_code == 200 and len(listed.json()) == 1

    settings = http.get(f"{_BASE}/programs/{pid}/alert-settings")
    assert settings.json() == {
        "untreated_lead_hours": 24,
        "upcoming_commitment_days": 7,
        "target_gap_ratio": "0.2",
    }
    put = http.put(
        f"{_BASE}/programs/{pid}/alert-settings",
        json={"untreated_lead_hours": 12, "target_gap_ratio": "0.3"},
    )
    assert put.status_code == 200, put.text
    assert put.json()["untreated_lead_hours"] == 12 and put.json()["target_gap_ratio"] == "0.3"
    reset = http.put(f"{_BASE}/programs/{pid}/alert-settings", json={"untreated_lead_hours": None})
    assert reset.json()["untreated_lead_hours"] == 24
    assert reset.json()["target_gap_ratio"] == "0.3"
    bad = http.put(f"{_BASE}/programs/{pid}/alert-settings", json={"untreated_lead_hours": 0})
    assert bad.status_code == 422
