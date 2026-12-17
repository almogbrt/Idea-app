"""Edith's GROWTH tools against a real Postgres: lead lookup by name or
phone, activity and status logging, the Trello follow-up, and the KPIs."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.growth.agent import GrowthAgent
from app.agents.growth.service import GrowthAgentService
from app.application.ports.agent_tool import ToolExecutionContext
from app.domain.entities import User
from app.domain.growth import (
    LeadActivityKind,
    LeadFilter,
    LeadSource,
    LeadStatus,
    ProgramStatus,
)
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from app.infrastructure.db.session import create_engine, create_session_factory
from tests.integration.conftest import TEST_DATABASE_URL, requires_postgres
from tests.integration.test_growth_crm import _BoardTrello, _crm

pytestmark = requires_postgres


@pytest.fixture
def trello() -> _BoardTrello:
    return _BoardTrello()


@pytest.fixture
def agent(trello: _BoardTrello) -> GrowthAgent:
    engine = create_engine(TEST_DATABASE_URL)
    return GrowthAgent(GrowthAgentService(create_session_factory(engine), trello))


async def _seed(session: AsyncSession) -> User:
    user = await SqlAlchemyUserRepository(session).create(
        f"sub-agent-{uuid.uuid4()}", f"agent-{uuid.uuid4()}@example.com", "Owner"
    )
    crm = _crm(session)
    program = await crm.create_program(
        user.id, name="GROWTH 60", start_date=date.today() - timedelta(days=5)
    )
    await crm.update_program(user.id, program.id, status=ProgramStatus.ACTIVE)
    for name, business, phone in (
        ("Dana Levi", "Cafe Dana", "050-1234567"),
        ("Dana Cohen", "Bakery", "052-7654321"),
        ("Avi", "Butcher Avi", None),
    ):
        await crm.create_lead(
            user.id,
            name=name,
            business_name=business,
            phone=phone,
            source=LeadSource.OTHER,
            program_id=program.id,
        )
    await session.commit()
    return user


def _ctx(user: User) -> ToolExecutionContext:
    return ToolExecutionContext(user_id=user.id, conversation_id=uuid.uuid4(), correlation_id="t")


async def _call(agent: GrowthAgent, name: str, user: User, **args: object) -> tuple[object, bool]:
    tool = next(t for t in agent.get_tools() if t.name == name)
    result = await tool.execute(dict(args), _ctx(user))
    try:
        return json.loads(result.content), result.is_error
    except json.JSONDecodeError:
        return result.content, result.is_error


async def test_find_lead_by_phone_hides_contact_details(
    db_session: AsyncSession, agent: GrowthAgent
) -> None:
    user = await _seed(db_session)
    found, error = await _call(agent, "growth_find_lead", user, query="0501234")
    assert not error
    assert isinstance(found, dict)
    assert [lead["name"] for lead in found["leads"]] == ["Dana Levi"]
    assert "phone" not in found["leads"][0] and "email" not in found["leads"][0]


async def test_log_activity_and_status(db_session: AsyncSession, agent: GrowthAgent) -> None:
    user = await _seed(db_session)
    # "Dana" is ambiguous: the tool asks instead of guessing.
    message, error = await _call(
        agent, "growth_log_activity", user, lead="Dana", kind="call", summary="Spoke"
    )
    assert error and isinstance(message, str) and "Several leads match" in message

    follow_up = (datetime.now(UTC) + timedelta(days=2)).replace(microsecond=0)
    logged, error = await _call(
        agent,
        "growth_log_activity",
        user,
        lead="Cafe Dana",
        kind=LeadActivityKind.CALL.value,
        summary="Interested in a menu review",
        next_follow_up_at=follow_up.isoformat(),
    )
    assert not error and isinstance(logged, dict) and logged["lead"] == "Dana Levi"

    # Lost needs a reason.
    _, error = await _call(agent, "growth_update_lead_status", user, lead="Avi", status="lost")
    assert error
    moved, error = await _call(
        agent, "growth_update_lead_status", user, lead="Avi", status="contacted"
    )
    assert not error and moved == {"lead": "Avi", "from": "new", "to": "contacted"}

    db_session.expire_all()
    leads = await SqlAlchemyGrowthRepository(db_session).list_leads(
        user.id, LeadFilter(q="Dana Levi"), 5, 0
    )
    lead = leads.items[0]
    assert lead.last_contact_at is not None
    assert lead.next_follow_up_at == follow_up


async def test_follow_up_card_once(
    db_session: AsyncSession, agent: GrowthAgent, trello: _BoardTrello
) -> None:
    user = await _seed(db_session)
    first, error = await _call(agent, "growth_open_follow_up", user, lead="Avi")
    assert not error and first == {"lead": "Avi", "card_created": True}
    again, _ = await _call(agent, "growth_open_follow_up", user, lead="Avi")
    assert again == {"lead": "Avi", "card_created": False}
    assert len(trello.descriptions) == 1


async def test_kpis_for_active_program(db_session: AsyncSession, agent: GrowthAgent) -> None:
    user = await _seed(db_session)
    board, error = await _call(agent, "growth_get_kpis", user)
    assert not error and isinstance(board, dict)
    assert board["program"] == "GROWTH 60"
    assert board["leads"] == 3
    assert board["currency"] == "ILS, before VAT"
    _, error = await _call(agent, "growth_get_kpis", user, program="nope")
    assert error


def test_statuses_cover_the_domain() -> None:
    tool = next(
        t
        for t in GrowthAgent(GrowthAgentService(None, None)).get_tools()  # type: ignore[arg-type]
        if t.name == "growth_update_lead_status"
    )
    assert tool.parameters_schema["properties"]["status"]["enum"] == [s.value for s in LeadStatus]
