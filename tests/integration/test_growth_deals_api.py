"""GROWTH stage 2 over HTTP: catalog, deal lifecycle, manual collection,
credit, schedule, costs, open balances, and the client-delete guard."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from tests.integration.conftest import requires_postgres
from tests.integration.test_growth_api import _committed_user, make_client  # noqa: F401

pytestmark = requires_postgres

_BASE = "/api/v1/growth"


async def test_deal_flow_over_http(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    user = await _committed_user(db_session, "deals")
    client = await SqlAlchemyClientRepository(db_session).create(user.id, "קפה דנה")
    await db_session.commit()
    http: TestClient = make_client(user)

    services = http.post(f"{_BASE}/services/load-defaults")
    assert services.status_code == 200, services.text
    menu = next(s for s in services.json() if s["code"] == "menu_profit")
    assert menu["list_price_net"] == "3900.00"

    created = http.post(
        f"{_BASE}/deals",
        json={"client_id": str(client.id), "service_id": menu["id"], "status": "won"},
    )
    assert created.status_code == 201, created.text
    deal = created.json()["deal"]
    assert deal["title"] == "Menu Profit" and deal["price_net"] == "3900.00"
    deal_id = deal["id"]

    paid = http.post(
        f"{_BASE}/payments/manual",
        json={"deal_id": deal_id, "amount_gross": "1180", "paid_at": "2026-12-10"},
    )
    assert paid.status_code == 201, paid.text
    assert paid.json()["source"] == "manual" and paid.json()["counts_as_collection"] is True

    credit = http.post(
        f"{_BASE}/deals/{deal_id}/credit",
        json={"amount_net": "400", "credited_at": "2026-12-11"},
    )
    assert credit.status_code == 200, credit.text
    assert credit.json()["totals"]["balance_net"] == "2500.00"

    schedule = http.put(
        f"{_BASE}/deals/{deal_id}/schedule",
        json={"items": [{"due_date": "2027-01-01", "amount_net": "2500"}]},
    )
    assert schedule.status_code == 200 and len(schedule.json()["schedule"]) == 1

    cost = http.post(f"{_BASE}/deals/{deal_id}/costs", json={"kind": "hours", "hours": "4"})
    assert cost.status_code == 201 and cost.json()["amount_net"] == "1000.00"

    detail = http.get(f"{_BASE}/deals/{deal_id}").json()
    assert detail["totals"]["profit_net"] == "2500.00"

    balances = http.get(f"{_BASE}/collections").json()
    assert balances["total_balance_net"] == "2500.00"
    assert balances["items"][0]["deal"]["id"] == deal_id

    listed = http.get(f"{_BASE}/deals", params={"status": ["won"], "q": "menu"}).json()
    assert listed["total"] == 1

    blocked = http.delete(f"/api/v1/clients/{client.id}")
    assert blocked.status_code == 409, blocked.text

    status_change = http.post(f"{_BASE}/deals/{deal_id}/status", json={"status": "cancelled"})
    assert status_change.status_code == 422 or status_change.status_code == 400
    cancelled = http.post(f"{_BASE}/deals/{deal_id}/cancel", json={"reason": "בוטל"})
    assert cancelled.json()["deal"]["status"] == "cancelled"


async def test_deal_validation_and_isolation(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]  # noqa: F811
    owner = await _committed_user(db_session, "deal-owner")
    stranger = await _committed_user(db_session, "deal-stranger")
    client = await SqlAlchemyClientRepository(db_session).create(owner.id, "לקוח")
    await db_session.commit()
    http_owner: TestClient = make_client(owner)
    http_stranger: TestClient = make_client(stranger)

    negative = http_owner.post(
        f"{_BASE}/deals", json={"client_id": str(client.id), "title": "x", "price_net": "-5"}
    )
    assert negative.status_code == 422
    no_client = http_owner.post(f"{_BASE}/deals", json={"title": "x", "price_net": "5"})
    assert no_client.status_code == 400 or no_client.status_code == 422

    deal = http_owner.post(
        f"{_BASE}/deals", json={"client_id": str(client.id), "title": "x", "price_net": "5"}
    ).json()["deal"]
    assert http_stranger.get(f"{_BASE}/deals/{deal['id']}").status_code == 404
    assert (
        http_stranger.post(
            f"{_BASE}/payments/manual",
            json={"deal_id": deal["id"], "amount_gross": "1", "paid_at": "2026-12-10"},
        ).status_code
        == 404
    )
    assert http_stranger.get(f"{_BASE}/deals").json()["total"] == 0
