"""GROWTH module, stage 1: growth programs, campaigns and lead management (CRM).

Rules that come from the GROWTH 60 spec and the owner's decisions:
- Leads are entered by hand (no webhook / ad-platform import at this stage).
- Possible duplicates are *shown*, never merged automatically.
- Quality is stored apart from status, and every status change is kept.
- Follow-ups live in Trello (the source of truth for tasks): a lead gets at
  most one Trello card, and nothing is written to the local `tasks` table.
- Converting a lead links it to an existing client or creates one; a project
  is created only when explicitly asked for.
- Nothing is ever sent to the lead from here.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.application.ports.client_repository import ClientRepositoryPort
from app.application.ports.growth_repository import GrowthRepositoryPort
from app.application.ports.project_repository import ProjectRepositoryPort
from app.application.ports.trello_port import TrelloPort
from app.core.exceptions import ExternalServiceError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.domain.entities import Client, Project, ProjectType
from app.domain.growth import (
    CONTACT_ACTIVITY_KINDS,
    DEFAULT_PROGRAM_DURATION_DAYS,
    DEFAULT_VAT_RATE,
    FUNNEL_ORDER,
    Campaign,
    ClientMatch,
    DuplicateCandidates,
    Funnel,
    FunnelStage,
    GrowthProgram,
    Lead,
    LeadActivity,
    LeadActivityKind,
    LeadFilter,
    LeadPage,
    LeadStatus,
    LeadStatusChange,
    normalize_email,
    normalize_phone,
)

logger = get_logger(__name__)

FOLLOW_UP_LIST_NAME = "צמיחה - מעקב"
"""Trello list that holds GROWTH follow-up cards; created on first use."""

_UNSET: Any = object()


@dataclass(slots=True)
class LeadDetail:
    lead: Lead
    status_changes: list[LeadStatusChange]
    activities: list[LeadActivity]
    duplicates: DuplicateCandidates


@dataclass(slots=True)
class CreatedLead:
    lead: Lead
    duplicates: DuplicateCandidates


@dataclass(slots=True)
class ConversionResult:
    lead: Lead
    client: Client
    client_created: bool
    project: Project | None


class GrowthCrmUseCase:
    def __init__(
        self,
        repository: GrowthRepositoryPort,
        clients: ClientRepositoryPort,
        projects: ProjectRepositoryPort,
        trello: TrelloPort | None = None,
    ) -> None:
        self._repo = repository
        self._clients = clients
        self._projects = projects
        self._trello = trello

    # --- programs ----------------------------------------------------------
    async def create_program(
        self,
        user_id: uuid.UUID,
        *,
        name: str,
        start_date: date,
        duration_days: int = DEFAULT_PROGRAM_DURATION_DAYS,
        vat_rate: Decimal = DEFAULT_VAT_RATE,
        status: str = "draft",
        notes: str | None = None,
    ) -> GrowthProgram:
        return await self._repo.create_program(
            user_id,
            name=name,
            start_date=start_date,
            duration_days=duration_days,
            vat_rate=vat_rate,
            status=status,
            notes=notes,
            settings={},
        )

    async def list_programs(self, user_id: uuid.UUID) -> list[GrowthProgram]:
        return await self._repo.list_programs(user_id)

    async def update_program(
        self, user_id: uuid.UUID, program_id: uuid.UUID, **fields: Any
    ) -> GrowthProgram:
        return await self._repo.update_program(user_id, program_id, **fields)

    async def delete_program(self, user_id: uuid.UUID, program_id: uuid.UUID) -> None:
        await self._repo.delete_program_if_empty(user_id, program_id)

    # --- campaigns ---------------------------------------------------------
    async def create_campaign(self, user_id: uuid.UUID, **fields: Any) -> Campaign:
        await self._ensure_program(user_id, fields.get("program_id"))
        return await self._repo.create_campaign(user_id, **fields)

    async def list_campaigns(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID | None = None,
        include_archived: bool = False,
    ) -> list[Campaign]:
        return await self._repo.list_campaigns(user_id, program_id, include_archived)

    async def update_campaign(
        self,
        user_id: uuid.UUID,
        campaign_id: uuid.UUID,
        *,
        archived: bool | None = None,
        **fields: Any,
    ) -> Campaign:
        if "program_id" in fields:
            await self._ensure_program(user_id, fields["program_id"])
        if archived is not None:
            fields["archived_at"] = datetime.now(UTC) if archived else None
        return await self._repo.update_campaign(user_id, campaign_id, **fields)

    # --- leads -------------------------------------------------------------
    async def create_lead(self, user_id: uuid.UUID, **fields: Any) -> CreatedLead:
        await self._ensure_program(user_id, fields.get("program_id"))
        await self._ensure_campaign(user_id, fields.get("campaign_id"))
        await self._ensure_client(user_id, fields.get("client_id"))
        phone_raw = fields.pop("phone", None)
        fields["phone_raw"] = phone_raw
        fields["phone_normalized"] = normalize_phone(phone_raw)
        fields["email"] = normalize_email(fields.get("email"))
        if fields.get("received_at") is None:
            fields["received_at"] = datetime.now(UTC)
        status = fields.get("status") or LeadStatus.NEW
        fields["status"] = status
        _check_exit_reason(LeadStatus(status), fields)
        lead = await self._repo.create_lead(user_id, **fields)
        await self._repo.add_status_change(user_id, lead.id, None, lead.status, "נקלט")
        duplicates = await self._duplicates_for(user_id, lead)
        return CreatedLead(lead=lead, duplicates=duplicates)

    async def get_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> LeadDetail:
        lead = await self._lead_or_raise(user_id, lead_id)
        return LeadDetail(
            lead=lead,
            status_changes=await self._repo.list_status_changes(user_id, lead_id),
            activities=await self._repo.list_activities(user_id, lead_id),
            duplicates=await self._duplicates_for(user_id, lead),
        )

    async def list_leads(
        self, user_id: uuid.UUID, lead_filter: LeadFilter, limit: int, offset: int
    ) -> LeadPage:
        return await self._repo.list_leads(user_id, lead_filter, limit, offset)

    async def update_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID, **fields: Any) -> Lead:
        """Edits the lead's details. Status has its own action
        (`change_status`) so that every change lands in the history."""
        await self._lead_or_raise(user_id, lead_id)
        if "status" in fields:
            raise ValidationError("Use the status action to change a lead's status.")
        if "program_id" in fields:
            await self._ensure_program(user_id, fields["program_id"])
        if "campaign_id" in fields:
            await self._ensure_campaign(user_id, fields["campaign_id"])
        if "phone" in fields:
            phone_raw = fields.pop("phone")
            fields["phone_raw"] = phone_raw
            fields["phone_normalized"] = normalize_phone(phone_raw)
        if "email" in fields:
            fields["email"] = normalize_email(fields["email"])
        return await self._repo.update_lead(user_id, lead_id, **fields)

    async def change_status(
        self,
        user_id: uuid.UUID,
        lead_id: uuid.UUID,
        status: LeadStatus,
        *,
        note: str | None = None,
        reason: str | None = None,
    ) -> Lead:
        lead = await self._lead_or_raise(user_id, lead_id)
        if lead.status == status:
            return lead
        fields: dict[str, Any] = {"status": status}
        if status == LeadStatus.LOST:
            fields["lost_reason"] = reason or lead.lost_reason
        elif status == LeadStatus.NOT_RELEVANT:
            fields["disqualify_reason"] = reason or lead.disqualify_reason
        _check_exit_reason(status, fields)
        updated = await self._repo.update_lead(user_id, lead_id, **fields)
        await self._repo.add_status_change(user_id, lead_id, lead.status, status, note)
        return updated

    async def archive_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID, archived: bool) -> Lead:
        await self._lead_or_raise(user_id, lead_id)
        return await self._repo.update_lead(
            user_id, lead_id, archived_at=datetime.now(UTC) if archived else None
        )

    async def mark_duplicate(
        self, user_id: uuid.UUID, lead_id: uuid.UUID, duplicate_of_id: uuid.UUID | None
    ) -> Lead:
        """Marks (or clears) "this lead is a duplicate of that one". The two
        rows stay as they are — nothing is merged or deleted."""
        await self._lead_or_raise(user_id, lead_id)
        if duplicate_of_id is not None:
            if duplicate_of_id == lead_id:
                raise ValidationError("A lead cannot be a duplicate of itself.")
            await self._lead_or_raise(user_id, duplicate_of_id)
        return await self._repo.update_lead(user_id, lead_id, duplicate_of_id=duplicate_of_id)

    async def duplicates(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> DuplicateCandidates:
        return await self._duplicates_for(user_id, await self._lead_or_raise(user_id, lead_id))

    async def link_client(
        self, user_id: uuid.UUID, lead_id: uuid.UUID, client_id: uuid.UUID | None
    ) -> Lead:
        await self._lead_or_raise(user_id, lead_id)
        await self._ensure_client(user_id, client_id)
        return await self._repo.update_lead(user_id, lead_id, client_id=client_id)

    async def convert(
        self,
        user_id: uuid.UUID,
        lead_id: uuid.UUID,
        *,
        client_id: uuid.UUID | None = None,
        create_project: bool = False,
        project_name: str | None = None,
        project_type: ProjectType = ProjectType.CONSULTING,
    ) -> ConversionResult:
        """Links the lead to a client — the one given, the one it's already
        linked to, or a new one built from the lead's details. Never creates a
        second client when one is already linked. A project is created only
        when `create_project` is set."""
        lead = await self._lead_or_raise(user_id, lead_id)
        target_id = client_id or lead.client_id
        client_created = False
        if target_id is not None:
            client = await self._ensure_client(user_id, target_id)
            assert client is not None
        else:
            client = await self._clients.create(user_id, lead.business_name or lead.name)
            client = await self._clients.update(
                client.id,
                email=lead.email,
                phone=lead.phone_raw,
                notes=f"נוצר מליד: {lead.name}" if lead.business_name else None,
            )
            client_created = True
        if lead.client_id != client.id:
            lead = await self._repo.update_lead(user_id, lead_id, client_id=client.id)
        project = None
        if create_project:
            project = await self._projects.create(
                user_id, project_name or client.name, client.id, project_type
            )
        return ConversionResult(
            lead=lead, client=client, client_created=client_created, project=project
        )

    # --- activities --------------------------------------------------------
    async def add_activity(
        self,
        user_id: uuid.UUID,
        lead_id: uuid.UUID,
        *,
        kind: LeadActivityKind,
        summary: str,
        occurred_at: datetime | None = None,
        next_follow_up_at: datetime | None | Any = _UNSET,
    ) -> LeadActivity:
        lead = await self._lead_or_raise(user_id, lead_id)
        when = occurred_at or datetime.now(UTC)
        activity = await self._repo.add_activity(
            user_id,
            kind=kind.value,
            occurred_at=when,
            summary=summary,
            lead_id=lead.id,
            client_id=lead.client_id,
        )
        changes: dict[str, Any] = {}
        if kind in CONTACT_ACTIVITY_KINDS and (
            lead.last_contact_at is None or when > lead.last_contact_at
        ):
            changes["last_contact_at"] = when
        if next_follow_up_at is not _UNSET:
            changes["next_follow_up_at"] = next_follow_up_at
        if changes:
            await self._repo.update_lead(user_id, lead.id, **changes)
        return activity

    async def list_activities(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> list[LeadActivity]:
        await self._lead_or_raise(user_id, lead_id)
        return await self._repo.list_activities(user_id, lead_id)

    # --- funnel ------------------------------------------------------------
    async def funnel(self, user_id: uuid.UUID, lead_filter: LeadFilter) -> Funnel:
        """Current status counts plus "ever reached" counts per stage, for
        unique leads only (leads marked as a duplicate are left out)."""
        unique = replace(lead_filter, unique_only=True)
        current = await self._repo.count_leads_by_status(user_id, unique)
        reached_by_lead = await self._repo.statuses_reached(user_id, unique)
        furthest: list[int] = []
        for statuses in reached_by_lead.values():
            positions = [FUNNEL_ORDER.index(s) for s in statuses if s in FUNNEL_ORDER]
            furthest.append(max(positions) if positions else -1)
        stages = [
            FunnelStage(
                status=status,
                current=current.get(status, 0),
                reached=sum(1 for position in furthest if position >= index),
            )
            for index, status in enumerate(FUNNEL_ORDER)
        ]
        return Funnel(
            total=len(furthest),
            stages=stages,
            lost=current.get(LeadStatus.LOST, 0),
            not_relevant=current.get(LeadStatus.NOT_RELEVANT, 0),
        )

    # --- Trello follow-up --------------------------------------------------
    async def ensure_follow_up_card(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> Lead:
        """Opens the lead's follow-up card in Trello, once. Only the name,
        business and interest go to Trello — never the phone or email."""
        lead = await self._lead_or_raise(user_id, lead_id)
        if lead.trello_card_id:
            return lead
        if self._trello is None:
            raise ExternalServiceError("Trello is not connected.")
        board = await self._trello.get_board()
        if board is None:
            raise ExternalServiceError("Trello is not connected.")
        follow_up_list = next((lst for lst in board.lists if lst.name == FOLLOW_UP_LIST_NAME), None)
        if follow_up_list is None:
            follow_up_list = await self._trello.create_list(FOLLOW_UP_LIST_NAME)
            if follow_up_list is None:
                raise ExternalServiceError("Could not create the Trello follow-up list.")
        title = f"מעקב ליד: {lead.name}"
        if lead.business_name:
            title += f" ({lead.business_name})"
        description = "\n".join(
            line
            for line in (
                f"עניין: {lead.service_interest}" if lead.service_interest else "",
                "נוצר ממודול הצמיחה ב-IDEA OS.",
            )
            if line
        )
        due = lead.next_follow_up_at.isoformat() if lead.next_follow_up_at else None
        card = await self._trello.create_card(follow_up_list.id, title, description, due)
        if card is None:
            raise ExternalServiceError("Could not create the Trello card.")
        logger.info("growth.follow_up_card_created", lead_id=str(lead.id))
        return await self._repo.update_lead(user_id, lead.id, trello_card_id=card.id)

    # --- helpers -----------------------------------------------------------
    async def _lead_or_raise(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> Lead:
        lead = await self._repo.get_lead(user_id, lead_id)
        if lead is None:
            raise NotFoundError("Lead not found", details={"lead_id": str(lead_id)})
        return lead

    async def _ensure_program(self, user_id: uuid.UUID, program_id: uuid.UUID | None) -> None:
        if program_id is not None and await self._repo.get_program(user_id, program_id) is None:
            raise NotFoundError("Program not found", details={"program_id": str(program_id)})

    async def _ensure_campaign(self, user_id: uuid.UUID, campaign_id: uuid.UUID | None) -> None:
        if campaign_id is not None and await self._repo.get_campaign(user_id, campaign_id) is None:
            raise NotFoundError("Campaign not found", details={"campaign_id": str(campaign_id)})

    async def _ensure_client(
        self, user_id: uuid.UUID, client_id: uuid.UUID | None
    ) -> Client | None:
        if client_id is None:
            return None
        client = await self._clients.get(client_id)
        if client is None or client.user_id != user_id:
            raise NotFoundError("Client not found", details={"client_id": str(client_id)})
        return client

    async def _duplicates_for(self, user_id: uuid.UUID, lead: Lead) -> DuplicateCandidates:
        leads = await self._repo.find_leads_by_contact(
            user_id, lead.phone_normalized, lead.email, exclude_lead_id=lead.id
        )
        matches: list[ClientMatch] = []
        if lead.phone_normalized or lead.email:
            for client in await self._clients.list_by_user(user_id):
                if lead.phone_normalized and normalize_phone(client.phone) == lead.phone_normalized:
                    matches.append(ClientMatch(client.id, client.name, "phone"))
                elif lead.email and normalize_email(client.email) == lead.email:
                    matches.append(ClientMatch(client.id, client.name, "email"))
        return DuplicateCandidates(leads=leads, clients=matches)


def _check_exit_reason(status: LeadStatus, fields: dict[str, Any]) -> None:
    if status == LeadStatus.LOST and not fields.get("lost_reason"):
        raise ValidationError("A lost lead needs a reason.")
    if status == LeadStatus.NOT_RELEVANT and not fields.get("disqualify_reason"):
        raise ValidationError("A lead marked not relevant needs a reason.")
