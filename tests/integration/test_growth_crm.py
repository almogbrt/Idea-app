"""GROWTH stage 1 (CRM and leads) against a real Postgres.

Covers the spec's acceptance cases that belong to this stage: duplicate
leads, conversion to an existing client, status history, permissions,
period filters, and Trello as the only place follow-ups are created.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.growth_crm import FOLLOW_UP_LIST_NAME, GrowthCrmUseCase
from app.core.exceptions import ExternalServiceError, NotFoundError, ValidationError
from app.domain.entities import TrelloBoard, TrelloList, User
from app.domain.growth import (
    CampaignChannel,
    LeadActivityKind,
    LeadFilter,
    LeadQuality,
    LeadSource,
    LeadStatus,
)
from app.infrastructure.db.models import ClientModel, ProjectModel, TaskModel
from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.project_repository import SqlAlchemyProjectRepository
from app.infrastructure.db.repositories.user_repository import SqlAlchemyUserRepository
from tests.conftest import FakeTrelloPort
from tests.integration.conftest import requires_postgres

pytestmark = requires_postgres


class _BoardTrello(FakeTrelloPort):
    def __init__(self, lists: list[TrelloList] | None = None) -> None:
        super().__init__()
        self.lists = lists or []
        self.created_lists: list[str] = []
        self.descriptions: list[str] = []
        self.dues: list[str | None] = []

    async def get_board(self) -> TrelloBoard | None:
        return TrelloBoard(
            id="board", name="הלוח שלי", url="", lists=self.lists, fetched_at=datetime.now(UTC)
        )

    async def create_list(self, name: str) -> TrelloList | None:
        created = TrelloList(id=f"list-{len(self.lists)}", name=name, cards=[])
        self.lists.append(created)
        self.created_lists.append(name)
        return created

    async def create_card(self, list_id, name, description="", due=None):  # type: ignore[no-untyped-def]
        self.descriptions.append(description)
        self.dues.append(due)
        return await super().create_card(list_id, name, description, due)


async def _user(session: AsyncSession, tag: str) -> User:
    return await SqlAlchemyUserRepository(session).create(
        f"sub-growth-{tag}-{uuid.uuid4()}", f"{tag}-{uuid.uuid4()}@example.com", "Owner"
    )


def _crm(session: AsyncSession, trello: FakeTrelloPort | None = None) -> GrowthCrmUseCase:
    return GrowthCrmUseCase(
        SqlAlchemyGrowthRepository(session),
        SqlAlchemyClientRepository(session),
        SqlAlchemyProjectRepository(session),
        trello,
    )


async def _lead(crm: GrowthCrmUseCase, user: User, **fields: object):  # type: ignore[no-untyped-def]
    values: dict[str, object] = {"name": "דנה", "source": LeadSource.PAID}
    values.update(fields)
    return (await crm.create_lead(user.id, **values)).lead


async def test_duplicate_lead_is_flagged_not_blocked_or_merged(db_session: AsyncSession) -> None:
    user = await _user(db_session, "dup")
    crm = _crm(db_session)
    first = await _lead(crm, user, phone="050-123 4567", email="Dana@Example.com")

    created = await crm.create_lead(
        user.id, name="דנה כהן", source=LeadSource.ORGANIC, phone="+972501234567"
    )

    assert created.lead.id != first.id
    assert [lead.id for lead in created.duplicates.leads] == [first.id]
    by_email = await crm.create_lead(
        user.id, name="D", source=LeadSource.OTHER, email="dana@example.com"
    )
    assert first.id in {lead.id for lead in by_email.duplicates.leads}
    page = await crm.list_leads(user.id, LeadFilter(), limit=50, offset=0)
    assert page.total == 3


async def test_duplicate_check_finds_existing_client(db_session: AsyncSession) -> None:
    user = await _user(db_session, "dupclient")
    clients = SqlAlchemyClientRepository(db_session)
    client = await clients.create(user.id, "שניצליה")
    await clients.update(client.id, phone="052-7654321")
    crm = _crm(db_session)

    created = await crm.create_lead(
        user.id, name="יוסי", source=LeadSource.REFERRAL, phone="0527654321"
    )

    assert [(m.client_id, m.matched_on) for m in created.duplicates.clients] == [
        (client.id, "phone")
    ]


async def test_mark_duplicate_keeps_both_rows_and_leaves_funnel(db_session: AsyncSession) -> None:
    user = await _user(db_session, "markdup")
    crm = _crm(db_session)
    original = await _lead(crm, user, phone="0501111111")
    copy = await _lead(crm, user, phone="0501111111")

    marked = await crm.mark_duplicate(user.id, copy.id, original.id)

    assert marked.duplicate_of_id == original.id
    assert (await crm.list_leads(user.id, LeadFilter(), 50, 0)).total == 2
    assert (await crm.funnel(user.id, LeadFilter())).total == 1
    with pytest.raises(ValidationError):
        await crm.mark_duplicate(user.id, original.id, original.id)


async def test_convert_to_existing_client_creates_no_new_client(db_session: AsyncSession) -> None:
    user = await _user(db_session, "convert-existing")
    client = await SqlAlchemyClientRepository(db_session).create(user.id, "BARON'S")
    crm = _crm(db_session)
    lead = await _lead(crm, user, business_name="BARON'S")

    result = await crm.convert(user.id, lead.id, client_id=client.id)
    again = await crm.convert(user.id, lead.id)

    assert result.client.id == client.id and not result.client_created
    assert again.client.id == client.id and not again.client_created
    assert result.project is None
    count = await db_session.scalar(
        select(func.count()).select_from(ClientModel).where(ClientModel.user_id == user.id)
    )
    assert count == 1


async def test_convert_creates_client_once_and_project_only_on_request(
    db_session: AsyncSession,
) -> None:
    user = await _user(db_session, "convert-new")
    crm = _crm(db_session)
    lead = await _lead(crm, user, business_name="ביזקו", phone="0509999999", email="b@z.co")

    first = await crm.convert(user.id, lead.id)
    second = await crm.convert(user.id, lead.id, create_project=True, project_name="אפיון")

    assert first.client_created and first.client.name == "ביזקו"
    assert first.client.phone == "0509999999" and first.client.email == "b@z.co"
    assert not second.client_created and second.client.id == first.client.id
    assert second.project is not None and second.project.client_id == first.client.id
    projects = await db_session.scalar(
        select(func.count()).select_from(ProjectModel).where(ProjectModel.user_id == user.id)
    )
    assert projects == 1


async def test_status_history_and_exit_reasons(db_session: AsyncSession) -> None:
    user = await _user(db_session, "status")
    crm = _crm(db_session)
    lead = await _lead(crm, user, quality=LeadQuality.HIGH)

    await crm.change_status(user.id, lead.id, LeadStatus.CONTACTED)
    await crm.change_status(user.id, lead.id, LeadStatus.RELEVANT, note="מתאים")
    with pytest.raises(ValidationError):
        await crm.change_status(user.id, lead.id, LeadStatus.LOST)
    lost = await crm.change_status(user.id, lead.id, LeadStatus.LOST, reason="מחיר")

    detail = await crm.get_lead(user.id, lead.id)
    assert [c.to_status for c in detail.status_changes] == [
        LeadStatus.NEW,
        LeadStatus.CONTACTED,
        LeadStatus.RELEVANT,
        LeadStatus.LOST,
    ]
    assert detail.status_changes[2].note == "מתאים"
    assert lost.lost_reason == "מחיר"
    assert lost.quality == LeadQuality.HIGH
    with pytest.raises(ValidationError):
        await crm.update_lead(user.id, lead.id, status=LeadStatus.NEW)


async def test_funnel_counts_stages_reached(db_session: AsyncSession) -> None:
    user = await _user(db_session, "funnel")
    crm = _crm(db_session)
    a = await _lead(crm, user)
    b = await _lead(crm, user)
    await _lead(crm, user)
    for status in (LeadStatus.CONTACTED, LeadStatus.RELEVANT, LeadStatus.MEETING_SCHEDULED):
        await crm.change_status(user.id, a.id, status)
    await crm.change_status(user.id, a.id, LeadStatus.LOST, reason="תזמון")
    await crm.change_status(user.id, b.id, LeadStatus.CONTACTED)

    funnel = await crm.funnel(user.id, LeadFilter())

    reached = {s.status: s.reached for s in funnel.stages}
    current = {s.status: s.current for s in funnel.stages}
    assert funnel.total == 3
    assert reached[LeadStatus.NEW] == 3
    assert reached[LeadStatus.CONTACTED] == 2
    assert reached[LeadStatus.RELEVANT] == 1
    assert reached[LeadStatus.MEETING_SCHEDULED] == 1
    assert reached[LeadStatus.MEETING_HELD] == 0
    assert current[LeadStatus.NEW] == 1 and current[LeadStatus.CONTACTED] == 1
    assert funnel.lost == 1


async def test_zero_leads_funnel_is_empty_not_an_error(db_session: AsyncSession) -> None:
    user = await _user(db_session, "zero")
    funnel = await _crm(db_session).funnel(user.id, LeadFilter())
    assert funnel.total == 0
    assert all(s.reached == 0 and s.current == 0 for s in funnel.stages)


async def test_activity_updates_last_contact_but_note_does_not(db_session: AsyncSession) -> None:
    user = await _user(db_session, "activity")
    crm = _crm(db_session)
    lead = await _lead(crm, user)
    call_time = datetime(2026, 12, 18, 9, 0, tzinfo=UTC)
    follow_up = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)

    await crm.add_activity(
        user.id,
        lead.id,
        kind=LeadActivityKind.CALL,
        summary="שיחת היכרות",
        occurred_at=call_time,
        next_follow_up_at=follow_up,
    )
    await crm.add_activity(
        user.id,
        lead.id,
        kind=LeadActivityKind.NOTE,
        summary="הערה פנימית",
        occurred_at=call_time + timedelta(days=1),
    )

    detail = await crm.get_lead(user.id, lead.id)
    assert detail.lead.last_contact_at == call_time
    assert detail.lead.next_follow_up_at == follow_up
    assert [a.kind for a in detail.activities] == [LeadActivityKind.NOTE, LeadActivityKind.CALL]


async def test_other_users_rows_are_not_found(db_session: AsyncSession) -> None:
    owner = await _user(db_session, "owner")
    other = await _user(db_session, "other")
    crm = _crm(db_session)
    lead = await _lead(crm, owner)
    program = await crm.create_program(owner.id, name="GROWTH 60", start_date=date(2026, 12, 20))
    others_client = await SqlAlchemyClientRepository(db_session).create(other.id, "זר")

    with pytest.raises(NotFoundError):
        await crm.get_lead(other.id, lead.id)
    with pytest.raises(NotFoundError):
        await crm.change_status(other.id, lead.id, LeadStatus.CONTACTED)
    with pytest.raises(NotFoundError):
        await crm.create_lead(other.id, name="x", source=LeadSource.PAID, program_id=program.id)
    with pytest.raises(NotFoundError):
        await crm.convert(owner.id, lead.id, client_id=others_client.id)
    assert (await crm.list_leads(other.id, LeadFilter(), 50, 0)).total == 0


async def test_filters_pagination_search_and_period(db_session: AsyncSession) -> None:
    user = await _user(db_session, "filters")
    crm = _crm(db_session)
    program = await crm.create_program(user.id, name="GROWTH 60", start_date=date(2026, 12, 20))
    campaign = await crm.create_campaign(
        user.id, name="מטא דצמבר", channel=CampaignChannel.META, is_paid=True,
        program_id=program.id,
    )
    base = datetime(2026, 12, 20, 8, 0, tzinfo=UTC)
    for i in range(5):
        await _lead(
            crm,
            user,
            name=f"ליד {i}",
            received_at=base + timedelta(days=i),
            campaign_id=campaign.id if i % 2 == 0 else None,
            program_id=program.id,
            phone=f"05012345{i:02d}",
            potential_value_net=Decimal("3900.00"),
        )
    archived = await _lead(crm, user, name="בארכיון")
    await crm.archive_lead(user.id, archived.id, True)

    first_page = await crm.list_leads(user.id, LeadFilter(), limit=2, offset=0)
    by_campaign = await crm.list_leads(user.id, LeadFilter(campaign_id=campaign.id), 50, 0)
    in_period = await crm.list_leads(
        user.id,
        LeadFilter(received_from=base + timedelta(days=1), received_to=base + timedelta(days=3)),
        50,
        0,
    )
    by_phone = await crm.list_leads(user.id, LeadFilter(q="050-1234503"), 50, 0)
    with_archived = await crm.list_leads(user.id, LeadFilter(include_archived=True), 50, 0)

    assert first_page.total == 5 and len(first_page.items) == 2
    assert first_page.items[0].name == "ליד 4"
    assert by_campaign.total == 3
    assert {lead.name for lead in in_period.items} == {"ליד 1", "ליד 2"}
    assert [lead.name for lead in by_phone.items] == ["ליד 3"]
    assert with_archived.total == 6
    assert by_campaign.items[0].potential_value_net == Decimal("3900.00")


async def test_follow_up_card_created_once_in_trello_without_contact_details(
    db_session: AsyncSession,
) -> None:
    user = await _user(db_session, "trello")
    trello = _BoardTrello()
    crm = _crm(db_session, trello)
    follow_up = datetime(2026, 12, 22, 7, 0, tzinfo=UTC)
    lead = await _lead(
        crm,
        user,
        business_name="מאפיית השכונה",
        phone="0501234567",
        email="baker@example.com",
        service_interest="Menu Profit",
        next_follow_up_at=follow_up,
    )

    first = await crm.ensure_follow_up_card(user.id, lead.id)
    second = await crm.ensure_follow_up_card(user.id, lead.id)

    assert first.trello_card_id is not None
    assert second.trello_card_id == first.trello_card_id
    assert trello.created_lists == [FOLLOW_UP_LIST_NAME]
    assert len(trello.created_cards) == 1
    assert "0501234567" not in trello.descriptions[0]
    assert "baker@example.com" not in trello.descriptions[0]
    assert trello.dues == [follow_up.isoformat()]
    tasks = await db_session.scalar(
        select(func.count()).select_from(TaskModel).where(TaskModel.user_id == user.id)
    )
    assert tasks == 0


async def test_follow_up_card_reuses_existing_list(db_session: AsyncSession) -> None:
    user = await _user(db_session, "trello-list")
    trello = _BoardTrello([TrelloList(id="existing", name=FOLLOW_UP_LIST_NAME, cards=[])])
    crm = _crm(db_session, trello)
    lead = await _lead(crm, user)

    await crm.ensure_follow_up_card(user.id, lead.id)

    assert trello.created_lists == []
    assert trello.created_cards[0][0] == "existing"


async def test_follow_up_card_when_trello_not_connected(db_session: AsyncSession) -> None:
    user = await _user(db_session, "no-trello")
    crm = _crm(db_session, FakeTrelloPort())  # get_board() -> None: not configured
    lead = await _lead(crm, user)

    with pytest.raises(ExternalServiceError):
        await crm.ensure_follow_up_card(user.id, lead.id)
    assert (await crm.get_lead(user.id, lead.id)).lead.trello_card_id is None


async def test_deleting_a_program_keeps_its_leads_unassigned(db_session: AsyncSession) -> None:
    user = await _user(db_session, "delprog")
    crm = _crm(db_session)
    mistake = await crm.create_program(user.id, name="GROWTH 60 2", start_date=date(2026, 12, 18))
    keep = await crm.create_program(user.id, name="GROWTH 60", start_date=date(2026, 12, 20))
    campaign = await crm.create_campaign(
        user.id, name="קמפיין ניסיון", channel=CampaignChannel.META, program_id=mistake.id
    )
    lead = await _lead(crm, user, program_id=mistake.id, campaign_id=campaign.id)

    await crm.delete_program(user.id, mistake.id)

    assert [p.id for p in await crm.list_programs(user.id)] == [keep.id]
    assert campaign.id not in [c.id for c in await crm.list_campaigns(user.id)]
    db_session.expire_all()
    kept = (await crm.get_lead(user.id, lead.id)).lead
    assert kept.program_id is None
    assert kept.campaign_id is None
    with pytest.raises(NotFoundError):
        await crm.delete_program(user.id, mistake.id)
