"""GROWTH module REST API, stage 4: dashboard KPIs, charts, weekly reviews
and alert thresholds. Owner-only, like the earlier stages."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query

from app.application.use_cases.growth_kpis import (
    AlertSettings,
    AlertSettingsUpdate,
    GrowthKpiUseCase,
    KpiFilter,
)
from app.core.container import RequestScopedServices
from app.core.exceptions import ExternalServiceError
from app.domain.entities import User
from app.domain.growth import LeadSource
from app.domain.growth_kpi import GrowthReview, ReviewDecision
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.growth_kpis import (
    AlertSettingsRequest,
    AlertSettingsView,
    ChartsView,
    CreateReviewRequest,
    DashboardView,
    ReviewView,
    UpdateReviewRequest,
)

router = APIRouter(prefix="/growth", tags=["growth"])


def get_kpis(scope: RequestScopedServices = Depends(get_request_scope)) -> GrowthKpiUseCase:
    if scope.growth_kpis is None:
        raise ExternalServiceError("The growth module is not available.")
    return scope.growth_kpis


def kpi_filter(
    period: str | None = Query(default=None, pattern=r"^(program|month_[1-9][0-9]?)$"),
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    service_id: uuid.UUID | None = None,
    source: LeadSource | None = None,
    campaign_id: uuid.UUID | None = None,
) -> KpiFilter:
    return KpiFilter(
        period=period,
        date_from=date_from,
        date_to=date_to,
        service_id=service_id,
        source=source,
        campaign_id=campaign_id,
    )


def _review(r: GrowthReview) -> ReviewView:
    return ReviewView.model_validate(r)


def _settings(settings: AlertSettings) -> AlertSettingsView:
    return AlertSettingsView.model_validate(settings, from_attributes=True)


@router.get("/programs/{program_id}/kpis", response_model=DashboardView)
async def dashboard(
    program_id: uuid.UUID,
    f: KpiFilter = Depends(kpi_filter),
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> DashboardView:
    d = await kpis.dashboard(user.id, program_id, f)
    return DashboardView.model_validate(
        {
            "program_id": d.program.id,
            "period": d.period,
            "start": d.start,
            "end": d.end,
            "days_elapsed": d.days_elapsed,
            "days_remaining": d.days_remaining,
            "targets_version": d.targets_version,
            "kpis": d.kpis,
            "attainment": d.attainment,
            "position": d.position,
        }
    )


@router.get("/programs/{program_id}/charts", response_model=ChartsView)
async def charts(
    program_id: uuid.UUID,
    f: KpiFilter = Depends(kpi_filter),
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> ChartsView:
    return ChartsView.model_validate(await kpis.charts(user.id, program_id, f))


@router.get("/programs/{program_id}/reviews", response_model=list[ReviewView])
async def list_reviews(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> list[ReviewView]:
    return [_review(r) for r in await kpis.list_reviews(user.id, program_id)]


@router.post("/programs/{program_id}/reviews", response_model=ReviewView, status_code=201)
async def create_review(
    program_id: uuid.UUID,
    body: CreateReviewRequest,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> ReviewView:
    return _review(await kpis.create_review(user.id, program_id, body.week_of))


@router.get("/reviews/{review_id}", response_model=ReviewView)
async def get_review(
    review_id: uuid.UUID,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> ReviewView:
    return _review(await kpis.get_review(user.id, review_id))


@router.patch("/reviews/{review_id}", response_model=ReviewView)
async def update_review(
    review_id: uuid.UUID,
    body: UpdateReviewRequest,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> ReviewView:
    decisions = (
        [ReviewDecision(d.decision, d.owner, d.due_date) for d in body.decisions]
        if body.decisions is not None
        else None
    )
    return _review(await kpis.update_review(user.id, review_id, body.conclusions, decisions))


@router.post("/reviews/{review_id}/finalize", response_model=ReviewView)
async def finalize_review(
    review_id: uuid.UUID,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> ReviewView:
    return _review(await kpis.finalize_review(user.id, review_id))


@router.get("/programs/{program_id}/alert-settings", response_model=AlertSettingsView)
async def get_alert_settings(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> AlertSettingsView:
    return _settings(await kpis.get_alert_settings(user.id, program_id))


@router.put("/programs/{program_id}/alert-settings", response_model=AlertSettingsView)
async def put_alert_settings(
    program_id: uuid.UUID,
    body: AlertSettingsRequest,
    user: User = Depends(get_current_user),
    kpis: GrowthKpiUseCase = Depends(get_kpis),
) -> AlertSettingsView:
    update = AlertSettingsUpdate(given=set(body.model_fields_set), **body.model_dump())
    return _settings(await kpis.update_alert_settings(user.id, program_id, update))
