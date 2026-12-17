"""GROWTH module REST API, stage 2: service catalog, deals, payment schedule,
collection links and delivery costs. Owner-only, like stage 1."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Response

from app.application.use_cases.growth_deals import GrowthDealsUseCase
from app.core.container import RequestScopedServices
from app.core.exceptions import ExternalServiceError, ValidationError
from app.domain.entities import User
from app.domain.growth_deals import DealDetail, DealFilter, DealStatus, DealWithTotals
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.growth_deals import (
    ArchiveDealRequest,
    CancelDealRequest,
    CreateCostRequest,
    CreateDealRequest,
    CreateServiceRequest,
    CreditRequest,
    DealCostView,
    DealDetailView,
    DealListItemView,
    DealPageView,
    DealStatusRequest,
    DealTotalsView,
    DealView,
    LinkDocumentRequest,
    ManualPaymentRequest,
    OpenBalancesView,
    PaymentCandidateView,
    PaymentLinkView,
    ReconcileRequest,
    ScheduleItemView,
    ServiceView,
    SetScheduleRequest,
    UpdateDealRequest,
    UpdateServiceRequest,
)

router = APIRouter(prefix="/growth", tags=["growth"])

MAX_PAGE_SIZE = 200
MAX_CANDIDATE_RANGE_DAYS = 370


def get_deals(scope: RequestScopedServices = Depends(get_request_scope)) -> GrowthDealsUseCase:
    if scope.growth_deals is None:
        raise ExternalServiceError("The growth module is not available.")
    return scope.growth_deals


# --- services ---------------------------------------------------------------
@router.get("/services", response_model=list[ServiceView])
async def list_services(
    include_inactive: bool = False,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> list[ServiceView]:
    services = await deals.list_services(user.id, include_inactive)
    return [ServiceView.model_validate(s) for s in services]


@router.post("/services", response_model=ServiceView, status_code=201)
async def create_service(
    body: CreateServiceRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> ServiceView:
    return ServiceView.model_validate(await deals.create_service(user.id, **body.model_dump()))


@router.patch("/services/{service_id}", response_model=ServiceView)
async def update_service(
    service_id: uuid.UUID,
    body: UpdateServiceRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> ServiceView:
    fields = body.model_dump(exclude_unset=True)
    fields = {k: v for k, v in fields.items() if v is not None or k in _CLEARABLE_SERVICE}
    return ServiceView.model_validate(await deals.update_service(user.id, service_id, **fields))


@router.post("/services/load-defaults", response_model=list[ServiceView])
async def load_default_services(
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> list[ServiceView]:
    return [ServiceView.model_validate(s) for s in await deals.load_default_services(user.id)]


# --- deals ------------------------------------------------------------------
@router.get("/deals", response_model=DealPageView)
async def list_deals(
    q: str | None = Query(default=None, max_length=200),
    status: list[DealStatus] = Query(default=[]),
    client_id: uuid.UUID | None = None,
    lead_id: uuid.UUID | None = None,
    program_id: uuid.UUID | None = None,
    service_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    closed_from: date | None = Query(default=None, alias="from"),
    closed_to: date | None = Query(default=None, alias="to"),
    include_archived: bool = False,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealPageView:
    page = await deals.list_deals(
        user.id,
        DealFilter(
            q=q,
            statuses=status,
            client_id=client_id,
            lead_id=lead_id,
            program_id=program_id,
            service_id=service_id,
            campaign_id=campaign_id,
            closed_from=closed_from,
            closed_to=closed_to,
            include_archived=include_archived,
        ),
        limit,
        offset,
    )
    return DealPageView(
        items=[_list_item(i) for i in page.items], total=page.total, limit=limit, offset=offset
    )


@router.post("/deals", response_model=DealDetailView, status_code=201)
async def create_deal(
    body: CreateDealRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(await deals.create_deal(user.id, **body.model_dump()))


@router.get("/deals/{deal_id}", response_model=DealDetailView)
async def get_deal(
    deal_id: uuid.UUID,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(await deals.get_deal(user.id, deal_id))


@router.patch("/deals/{deal_id}", response_model=DealDetailView)
async def update_deal(
    deal_id: uuid.UUID,
    body: UpdateDealRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    fields = body.model_dump(exclude_unset=True)
    fields = {k: v for k, v in fields.items() if v is not None or k not in _REQUIRED_DEAL}
    return _detail(await deals.update_deal(user.id, deal_id, **fields))


@router.post("/deals/{deal_id}/status", response_model=DealDetailView)
async def set_deal_status(
    deal_id: uuid.UUID,
    body: DealStatusRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(await deals.set_status(user.id, deal_id, body.status, body.closed_at))


@router.post("/deals/{deal_id}/cancel", response_model=DealDetailView)
async def cancel_deal(
    deal_id: uuid.UUID,
    body: CancelDealRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(await deals.cancel_deal(user.id, deal_id, body.reason))


@router.post("/deals/{deal_id}/archive", response_model=DealDetailView)
async def archive_deal(
    deal_id: uuid.UUID,
    body: ArchiveDealRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(await deals.archive_deal(user.id, deal_id, body.archived))


@router.post("/deals/{deal_id}/credit", response_model=DealDetailView)
async def add_credit(
    deal_id: uuid.UUID,
    body: CreditRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    return _detail(
        await deals.add_credit(user.id, deal_id, body.amount_net, body.credited_at, body.reference)
    )


@router.put("/deals/{deal_id}/schedule", response_model=DealDetailView)
async def set_schedule(
    deal_id: uuid.UUID,
    body: SetScheduleRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealDetailView:
    items = [(i.due_date, i.amount_net, i.description) for i in body.items]
    return _detail(await deals.set_schedule(user.id, deal_id, items))


@router.post("/deals/{deal_id}/costs", response_model=DealCostView, status_code=201)
async def add_cost(
    deal_id: uuid.UUID,
    body: CreateCostRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> DealCostView:
    cost = await deals.add_cost(
        user.id,
        deal_id,
        body.kind,
        hours=body.hours,
        hourly_value=body.hourly_value,
        amount_net=body.amount_net,
        description=body.description,
    )
    return DealCostView.model_validate(cost)


@router.delete("/deals/{deal_id}/costs/{cost_id}", status_code=204)
async def delete_cost(
    deal_id: uuid.UUID,
    cost_id: uuid.UUID,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> Response:
    await deals.delete_cost(user.id, deal_id, cost_id)
    return Response(status_code=204)


# --- collection -------------------------------------------------------------
@router.get("/payments/candidates", response_model=list[PaymentCandidateView])
async def payment_candidates(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    client_id: uuid.UUID | None = None,
    include_allocated: bool = False,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> list[PaymentCandidateView]:
    today = datetime.now(UTC).date()
    to_date = to_date or today
    from_date = from_date or (to_date - timedelta(days=60))
    if from_date > to_date or (to_date - from_date).days > MAX_CANDIDATE_RANGE_DAYS:
        raise ValidationError("טווח התאריכים לא תקין (עד שנה).")
    candidates = await deals.payment_candidates(
        user.id, from_date, to_date, client_id, only_unallocated=not include_allocated
    )
    return [PaymentCandidateView.model_validate(c) for c in candidates]


@router.post("/payments/links", response_model=PaymentLinkView, status_code=201)
async def link_document(
    body: LinkDocumentRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> PaymentLinkView:
    link = await deals.link_document(
        user.id,
        body.deal_id,
        body.external_id,
        body.document_date,
        amount_gross=body.amount_gross,
        amount_net=body.amount_net,
        schedule_item_id=body.schedule_item_id,
    )
    return PaymentLinkView.model_validate(link)


@router.post("/payments/manual", response_model=PaymentLinkView, status_code=201)
async def add_manual_payment(
    body: ManualPaymentRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> PaymentLinkView:
    link = await deals.add_manual_payment(
        user.id,
        body.deal_id,
        amount_gross=body.amount_gross,
        amount_net=body.amount_net,
        paid_at=body.paid_at,
        reference=body.reference,
        schedule_item_id=body.schedule_item_id,
    )
    return PaymentLinkView.model_validate(link)


@router.post("/payments/{link_id}/reconcile", response_model=PaymentLinkView)
async def reconcile_payment(
    link_id: uuid.UUID,
    body: ReconcileRequest,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> PaymentLinkView:
    return PaymentLinkView.model_validate(
        await deals.reconcile(user.id, link_id, body.with_link_id)
    )


@router.post("/payments/{link_id}/archive", response_model=PaymentLinkView)
async def archive_payment(
    link_id: uuid.UUID,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> PaymentLinkView:
    return PaymentLinkView.model_validate(await deals.archive_link(user.id, link_id))


@router.get("/collections", response_model=OpenBalancesView)
async def open_balances(
    program_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    deals: GrowthDealsUseCase = Depends(get_deals),
) -> OpenBalancesView:
    balances = await deals.open_balances(user.id, program_id)
    return OpenBalancesView(
        items=[_list_item(i) for i in balances.items],
        total_value_net=balances.total_value_net,
        total_collected_net=balances.total_collected_net,
        total_balance_net=balances.total_balance_net,
    )


# --- mapping ----------------------------------------------------------------
_CLEARABLE_SERVICE = {"list_price_net", "default_months"}
_REQUIRED_DEAL = {"client_id", "title", "price_net", "vat_rate"}


def _list_item(item: DealWithTotals) -> DealListItemView:
    return DealListItemView(
        deal=DealView.model_validate(item.deal),
        totals=DealTotalsView.model_validate(item.totals),
    )


def _detail(detail: DealDetail) -> DealDetailView:
    return DealDetailView(
        deal=DealView.model_validate(detail.deal),
        totals=DealTotalsView.model_validate(detail.totals),
        schedule=[ScheduleItemView.model_validate(s) for s in detail.schedule],
        links=[PaymentLinkView.model_validate(link) for link in detail.links],
        costs=[DealCostView.model_validate(c) for c in detail.costs],
    )
