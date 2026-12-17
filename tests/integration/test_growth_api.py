"""GROWTH REST API over a real Postgres: validation, ownership and the main flow."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.domain.entities import User
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from app.interfaces.api.dependencies import get_current_user
from tests.integration.conftest import TEST_DATABASE_URL, TEST_REDIS_URL, requires_postgres

pytestmark = requires_postgres


@pytest.fixture
def make_client(monkeypatch: pytest.MonkeyPatch) -> Iterator[object]:
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.setenv("JWT_SIGNING_KEY", "test-signing-key-not-for-production")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("GOOGLE_OAUTH_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("DATABASE_URL", TEST_DATABASE_URL)
    monkeypatch.setenv("REDIS_URL", TEST_REDIS_URL)
    get_settings.cache_clear()
    clients: list[TestClient] = []

    def _make(user: User) -> TestClient:
        from app.main import create_app

        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: user
        client = TestClient(app)
        client.__enter__()
        clients.append(client)
        return client

    yield _make
    for client in clients:
        client.__exit__(None, None, None)
    get_settings.cache_clear()


async def _committed_user(session: AsyncSession, tag: str) -> User:
    user = await SqlAlchemyUserRepository(session).create(
        f"sub-api-{tag}-{uuid.uuid4()}", f"api-{tag}-{uuid.uuid4()}@example.com", "Owner"
    )
    await session.commit()
    return user


async def test_lead_flow_over_http(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]
    user = await _committed_user(db_session, "flow")
    http: TestClient = make_client(user)

    program = http.post(
        "/api/v1/growth/programs",
        json={"name": "GROWTH 60", "start_date": "2026-12-20"},
    )
    assert program.status_code == 201, program.text
    assert program.json()["end_date"] == "2027-02-17"
    program_id = program.json()["id"]

    created = http.post(
        "/api/v1/growth/leads",
        json={
            "name": "דנה",
            "business_name": "קפה דנה",
            "source": "paid",
            "phone": "050-123 4567",
            "program_id": program_id,
            "potential_value_net": "3900.00",
            "next_follow_up_at": "2026-12-21T09:00:00+02:00",
        },
    )
    assert created.status_code == 201, created.text
    lead = created.json()["lead"]
    assert lead["phone_normalized"] == "+972501234567"
    assert lead["status"] == "new"
    assert created.json()["duplicates"] == {"leads": [], "clients": []}

    status = http.post(
        f"/api/v1/growth/leads/{lead['id']}/status", json={"status": "not_relevant"}
    )
    assert status.status_code == 422
    status = http.post(
        f"/api/v1/growth/leads/{lead['id']}/status", json={"status": "contacted", "note": "חזרתי"}
    )
    assert status.status_code == 200

    activity = http.post(
        f"/api/v1/growth/leads/{lead['id']}/activities",
        json={"kind": "call", "summary": "שיחה ראשונה"},
    )
    assert activity.status_code == 201

    patched = http.patch(
        f"/api/v1/growth/leads/{lead['id']}", json={"notes": None, "quality": "high"}
    )
    assert patched.status_code == 200 and patched.json()["quality"] == "high"

    detail = http.get(f"/api/v1/growth/leads/{lead['id']}").json()
    assert [c["to_status"] for c in detail["status_changes"]] == ["new", "contacted"]
    assert detail["lead"]["last_contact_at"] is not None
    assert len(detail["activities"]) == 1

    listing = http.get(
        "/api/v1/growth/leads", params={"status": ["contacted"], "limit": 10, "q": "קפה"}
    ).json()
    assert listing["total"] == 1 and listing["limit"] == 10

    converted = http.post(f"/api/v1/growth/leads/{lead['id']}/convert", json={})
    assert converted.status_code == 200
    assert converted.json()["client_created"] is True
    assert converted.json()["client_name"] == "קפה דנה"

    funnel = http.get("/api/v1/growth/funnel", params={"program_id": program_id}).json()
    assert funnel["total"] == 1


async def test_validation_errors(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]
    user = await _committed_user(db_session, "validation")
    http: TestClient = make_client(user)

    naive_time = http.post(
        "/api/v1/growth/leads",
        json={"name": "x", "source": "paid", "next_follow_up_at": "2026-12-21T09:00:00"},
    )
    bad_email = http.post(
        "/api/v1/growth/leads", json={"name": "x", "source": "paid", "email": "not-an-email"}
    )
    negative = http.post(
        "/api/v1/growth/leads", json={"name": "x", "source": "paid", "potential_value_net": "-1"}
    )
    bad_source = http.post("/api/v1/growth/leads", json={"name": "x", "source": "tiktok"})
    too_many = http.get("/api/v1/growth/leads", params={"limit": 1000})

    for response in (naive_time, bad_email, negative, bad_source, too_many):
        assert response.status_code == 422, response.text


async def test_other_users_lead_is_404(db_session: AsyncSession, make_client) -> None:  # type: ignore[no-untyped-def]
    owner = await _committed_user(db_session, "owner")
    stranger = await _committed_user(db_session, "stranger")
    lead_id = make_client(owner).post(
        "/api/v1/growth/leads", json={"name": "פרטי", "source": "organic"}
    ).json()["lead"]["id"]

    http: TestClient = make_client(stranger)
    assert http.get(f"/api/v1/growth/leads/{lead_id}").status_code == 404
    assert http.patch(f"/api/v1/growth/leads/{lead_id}", json={"name": "x"}).status_code == 404
    assert http.get("/api/v1/growth/leads").json()["total"] == 0


def test_growth_requires_login(make_client) -> None:  # type: ignore[no-untyped-def]
    from app.main import create_app

    with TestClient(create_app()) as http:
        assert http.get("/api/v1/growth/leads").status_code == 401
