"""GROWTH module REST API, stage 1: programs, campaigns and leads (CRM).

Every endpoint is owner-only (`get_current_user`); rows that belong to
another user answer 404, the same as rows that don't exist.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.core.container import RequestScopedServices
from app.core.exceptions import ExternalServiceError
from app.domain.entities import User
from app.domain.growth import (
    Campaign,
    DuplicateCandidates,
    GrowthProgram,
    Lead,
    LeadFilter,
    LeadQuality,
    LeadSource,
    LeadStatus,
)
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.growth import (
    ActivityView,
    ArchiveRequest,
    CampaignView,
    ChangeStatusRequest,
    ClientMatchView,
    ConversionView,
    ConvertLeadRequest,
    CreateActivityRequest,
    CreateCampaignRequest,
    CreatedLeadView,
    CreateLeadRequest,
    CreateProgramRequest,
    DuplicatesView,
    FunnelStageView,
    FunnelView,
    LeadDetailView,
    LeadPageView,
    LeadView,
    LinkClientRequest,
    MarkDuplicateRequest,
    ProgramView,
    StatusChangeView,
    UpdateCampaignRequest,
    UpdateLeadRequest,
    UpdateProgramRequest,
)

router = APIRouter(prefix="/growth", tags=["growth"])

MAX_PAGE_SIZE = 200


def get_growth(scope: RequestScopedServices = Depends(get_request_scope)) -> GrowthCrmUseCase:
    if scope.growth_crm is None:
        raise ExternalServiceError("The growth module is not available.")
    return scope.growth_crm


# --- programs ---------------------------------------------------------------
@router.get("/programs", response_model=list[ProgramView])
async def list_programs(
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> list[ProgramView]:
    return [_program_view(p) for p in await growth.list_programs(user.id)]


@router.post("/programs", response_model=ProgramView, status_code=201)
async def create_program(
    body: CreateProgramRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> ProgramView:
    program = await growth.create_program(
        user.id,
        name=body.name,
        start_date=body.start_date,
        duration_days=body.duration_days,
        vat_rate=body.vat_rate,
        status=body.status,
        notes=body.notes,
    )
    return _program_view(program)


@router.patch("/programs/{program_id}", response_model=ProgramView)
async def update_program(
    program_id: uuid.UUID,
    body: UpdateProgramRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> ProgramView:
    fields = _non_null(body.model_dump(exclude_unset=True), keep={"notes"})
    return _program_view(await growth.update_program(user.id, program_id, **fields))


@router.delete("/programs/{program_id}", status_code=204)
async def delete_program(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> None:
    """A program with no leads, deals or expenses can be deleted, with its setup."""
    await growth.delete_program(user.id, program_id)


# --- campaigns --------------------------------------------------------------
@router.get("/campaigns", response_model=list[CampaignView])
async def list_campaigns(
    program_id: uuid.UUID | None = None,
    include_archived: bool = False,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> list[CampaignView]:
    campaigns = await growth.list_campaigns(user.id, program_id, include_archived)
    return [_campaign_view(c) for c in campaigns]


@router.post("/campaigns", response_model=CampaignView, status_code=201)
async def create_campaign(
    body: CreateCampaignRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> CampaignView:
    return _campaign_view(await growth.create_campaign(user.id, **body.model_dump()))


@router.patch("/campaigns/{campaign_id}", response_model=CampaignView)
async def update_campaign(
    campaign_id: uuid.UUID,
    body: UpdateCampaignRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> CampaignView:
    fields = _non_null(
        body.model_dump(exclude_unset=True),
        keep={"program_id", "start_date", "end_date", "planned_budget_net"},
    )
    return _campaign_view(await growth.update_campaign(user.id, campaign_id, **fields))


# --- leads ------------------------------------------------------------------
@router.get("/leads", response_model=LeadPageView)
async def list_leads(
    q: str | None = Query(default=None, max_length=100),
    status: list[LeadStatus] = Query(default=[]),
    quality: LeadQuality | None = None,
    source: LeadSource | None = None,
    campaign_id: uuid.UUID | None = None,
    program_id: uuid.UUID | None = None,
    follow_up_due: bool = False,
    received_from: AwareDatetime | None = None,
    received_to: AwareDatetime | None = None,
    include_archived: bool = False,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadPageView:
    lead_filter = LeadFilter(
        q=q or None,
        statuses=status,
        quality=quality,
        source=source,
        campaign_id=campaign_id,
        program_id=program_id,
        follow_up_due_before=datetime.now(UTC) if follow_up_due else None,
        received_from=received_from,
        received_to=received_to,
        include_archived=include_archived,
    )
    page = await growth.list_leads(user.id, lead_filter, limit, offset)
    return LeadPageView(
        items=[_lead_view(lead) for lead in page.items],
        total=page.total,
        limit=limit,
        offset=offset,
    )


@router.post("/leads", response_model=CreatedLeadView, status_code=201)
async def create_lead(
    body: CreateLeadRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> CreatedLeadView:
    created = await growth.create_lead(user.id, **body.model_dump())
    return CreatedLeadView(
        lead=_lead_view(created.lead), duplicates=_duplicates_view(created.duplicates)
    )


@router.get("/leads/{lead_id}", response_model=LeadDetailView)
async def get_lead(
    lead_id: uuid.UUID,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadDetailView:
    detail = await growth.get_lead(user.id, lead_id)
    return LeadDetailView(
        lead=_lead_view(detail.lead),
        status_changes=[
            StatusChangeView(
                id=c.id,
                from_status=c.from_status,
                to_status=c.to_status,
                changed_at=c.changed_at,
                note=c.note,
            )
            for c in detail.status_changes
        ],
        activities=[
            ActivityView(
                id=a.id,
                kind=a.kind,
                occurred_at=a.occurred_at,
                summary=a.summary,
                created_at=a.created_at,
            )
            for a in detail.activities
        ],
        duplicates=_duplicates_view(detail.duplicates),
    )


_REQUIRED = {"name", "source", "quality", "received_at"}
"""Lead fields that can be changed but never cleared."""


@router.patch("/leads/{lead_id}", response_model=LeadView)
async def update_lead(
    lead_id: uuid.UUID,
    body: UpdateLeadRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    fields = _non_null(
        body.model_dump(exclude_unset=True), keep=set(UpdateLeadRequest.model_fields) - _REQUIRED
    )
    return _lead_view(await growth.update_lead(user.id, lead_id, **fields))


@router.post("/leads/{lead_id}/status", response_model=LeadView)
async def change_lead_status(
    lead_id: uuid.UUID,
    body: ChangeStatusRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    lead = await growth.change_status(
        user.id, lead_id, body.status, note=body.note, reason=body.reason
    )
    return _lead_view(lead)


@router.post("/leads/{lead_id}/archive", response_model=LeadView)
async def archive_lead(
    lead_id: uuid.UUID,
    body: ArchiveRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    return _lead_view(await growth.archive_lead(user.id, lead_id, body.archived))


@router.get("/leads/{lead_id}/duplicates", response_model=DuplicatesView)
async def lead_duplicates(
    lead_id: uuid.UUID,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> DuplicatesView:
    return _duplicates_view(await growth.duplicates(user.id, lead_id))


@router.post("/leads/{lead_id}/mark-duplicate", response_model=LeadView)
async def mark_duplicate(
    lead_id: uuid.UUID,
    body: MarkDuplicateRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    return _lead_view(await growth.mark_duplicate(user.id, lead_id, body.duplicate_of_id))


@router.post("/leads/{lead_id}/link-client", response_model=LeadView)
async def link_client(
    lead_id: uuid.UUID,
    body: LinkClientRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    return _lead_view(await growth.link_client(user.id, lead_id, body.client_id))


@router.post("/leads/{lead_id}/convert", response_model=ConversionView)
async def convert_lead(
    lead_id: uuid.UUID,
    body: ConvertLeadRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> ConversionView:
    result = await growth.convert(
        user.id,
        lead_id,
        client_id=body.client_id,
        create_project=body.create_project,
        project_name=body.project_name,
        project_type=body.project_type,
    )
    return ConversionView(
        lead=_lead_view(result.lead),
        client_id=result.client.id,
        client_name=result.client.name,
        client_created=result.client_created,
        project_id=result.project.id if result.project else None,
    )


@router.get("/leads/{lead_id}/activities", response_model=list[ActivityView])
async def list_activities(
    lead_id: uuid.UUID,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> list[ActivityView]:
    activities = await growth.list_activities(user.id, lead_id)
    return [
        ActivityView(
            id=a.id,
            kind=a.kind,
            occurred_at=a.occurred_at,
            summary=a.summary,
            created_at=a.created_at,
        )
        for a in activities
    ]


@router.post("/leads/{lead_id}/activities", response_model=ActivityView, status_code=201)
async def add_activity(
    lead_id: uuid.UUID,
    body: CreateActivityRequest,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> ActivityView:
    extra: dict[str, Any] = {}
    if "next_follow_up_at" in body.model_fields_set:
        extra["next_follow_up_at"] = body.next_follow_up_at
    activity = await growth.add_activity(
        user.id,
        lead_id,
        kind=body.kind,
        summary=body.summary,
        occurred_at=body.occurred_at,
        **extra,
    )
    return ActivityView(
        id=activity.id,
        kind=activity.kind,
        occurred_at=activity.occurred_at,
        summary=activity.summary,
        created_at=activity.created_at,
    )


@router.post("/leads/{lead_id}/trello-card", response_model=LeadView)
async def create_follow_up_card(
    lead_id: uuid.UUID,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> LeadView:
    return _lead_view(await growth.ensure_follow_up_card(user.id, lead_id))


@router.get("/funnel", response_model=FunnelView)
async def funnel(
    program_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    source: LeadSource | None = None,
    received_from: AwareDatetime | None = None,
    received_to: AwareDatetime | None = None,
    user: User = Depends(get_current_user),
    growth: GrowthCrmUseCase = Depends(get_growth),
) -> FunnelView:
    result = await growth.funnel(
        user.id,
        LeadFilter(
            program_id=program_id,
            campaign_id=campaign_id,
            source=source,
            received_from=received_from,
            received_to=received_to,
        ),
    )
    return FunnelView(
        total=result.total,
        stages=[
            FunnelStageView(status=s.status, current=s.current, reached=s.reached)
            for s in result.stages
        ],
        lost=result.lost,
        not_relevant=result.not_relevant,
    )


# --- views ------------------------------------------------------------------
def _non_null(fields: dict[str, Any], keep: set[str]) -> dict[str, Any]:
    """Drops explicit nulls for fields that may not be cleared."""
    return {k: v for k, v in fields.items() if v is not None or k in keep}


def _program_view(p: GrowthProgram) -> ProgramView:
    return ProgramView(
        id=p.id,
        name=p.name,
        start_date=p.start_date,
        end_date=p.end_date,
        duration_days=p.duration_days,
        status=p.status,
        vat_rate=p.vat_rate,
        notes=p.notes,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _campaign_view(c: Campaign) -> CampaignView:
    return CampaignView(
        id=c.id,
        program_id=c.program_id,
        name=c.name,
        channel=c.channel,
        is_paid=c.is_paid,
        status=c.status,
        start_date=c.start_date,
        end_date=c.end_date,
        planned_budget_net=c.planned_budget_net,
        archived=c.archived_at is not None,
        created_at=c.created_at,
    )


def _lead_view(lead: Lead) -> LeadView:
    return LeadView(
        id=lead.id,
        name=lead.name,
        business_name=lead.business_name,
        phone=lead.phone_raw,
        phone_normalized=lead.phone_normalized,
        email=lead.email,
        received_at=lead.received_at,
        source=lead.source,
        channel=lead.channel,
        program_id=lead.program_id,
        campaign_id=lead.campaign_id,
        ad_name=lead.ad_name,
        service_interest=lead.service_interest,
        quality=lead.quality,
        status=lead.status,
        potential_value_net=lead.potential_value_net,
        last_contact_at=lead.last_contact_at,
        next_follow_up_at=lead.next_follow_up_at,
        disqualify_reason=lead.disqualify_reason,
        lost_reason=lead.lost_reason,
        notes=lead.notes,
        client_id=lead.client_id,
        duplicate_of_id=lead.duplicate_of_id,
        trello_card_id=lead.trello_card_id,
        archived=lead.archived_at is not None,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
    )


def _duplicates_view(d: DuplicateCandidates) -> DuplicatesView:
    return DuplicatesView(
        leads=[_lead_view(lead) for lead in d.leads],
        clients=[
            ClientMatchView(client_id=m.client_id, name=m.name, matched_on=m.matched_on)
            for m in d.clients
        ],
    )
