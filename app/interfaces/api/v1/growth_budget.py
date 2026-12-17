"""GROWTH module REST API, stage 3: marketing expenses, budgets and
versioned targets. Owner-only, like stages 1 and 2."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, Query

from app.application.use_cases.growth_budget import GrowthBudgetUseCase
from app.core.container import RequestScopedServices
from app.core.exceptions import ExternalServiceError
from app.domain.entities import User
from app.domain.growth_budget import (
    CurrentTargets,
    ExpenseFilter,
    ExpensePaymentStatus,
    ExpenseType,
    MarketingExpense,
)
from app.interfaces.api.dependencies import get_current_user, get_request_scope
from app.interfaces.api.schemas.growth_budget import (
    ArchiveExpenseRequest,
    BudgetSummaryView,
    BudgetWindowView,
    CampaignBudgetView,
    CommitmentsView,
    CreateExpenseRequest,
    CurrentTargetsView,
    ExpensePageView,
    ExpenseView,
    SetTargetsRequest,
    TargetCellView,
    TargetVersionView,
    UpdateExpenseRequest,
)

router = APIRouter(prefix="/growth", tags=["growth"])

MAX_PAGE_SIZE = 200
_CLEARABLE_EXPENSE = {
    "campaign_id",
    "description",
    "charge_date",
    "paid_date",
    "paid_amount",
    "reference",
}


def get_budget(scope: RequestScopedServices = Depends(get_request_scope)) -> GrowthBudgetUseCase:
    if scope.growth_budget is None:
        raise ExternalServiceError("The growth module is not available.")
    return scope.growth_budget


def _expense(e: MarketingExpense, today: date | None = None) -> ExpenseView:
    view = ExpenseView.model_validate(e)
    view.overdue = e.is_overdue(today or datetime.now(UTC).date())
    return view


def _targets(t: CurrentTargets) -> CurrentTargetsView:
    return CurrentTargetsView(
        version=t.version, entries=[TargetCellView.model_validate(e) for e in t.entries]
    )


# --- expenses ---------------------------------------------------------------
@router.get("/expenses", response_model=ExpensePageView)
async def list_expenses(
    program_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    expense_type: ExpenseType | None = None,
    payment_status: ExpensePaymentStatus | None = None,
    include_archived: bool = False,
    limit: int = Query(default=50, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> ExpensePageView:
    page = await budget.list_expenses(
        user.id,
        ExpenseFilter(
            program_id=program_id,
            campaign_id=campaign_id,
            expense_type=expense_type,
            payment_status=payment_status,
            include_archived=include_archived,
        ),
        limit,
        offset,
    )
    return ExpensePageView(
        items=[_expense(e) for e in page.items], total=page.total, limit=limit, offset=offset
    )


@router.post("/expenses", response_model=ExpenseView, status_code=201)
async def create_expense(
    body: CreateExpenseRequest,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> ExpenseView:
    fields = body.model_dump()
    program_id = fields.pop("program_id")
    return _expense(await budget.create_expense(user.id, program_id, **fields))


@router.get("/expenses/{expense_id}", response_model=ExpenseView)
async def get_expense(
    expense_id: uuid.UUID,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> ExpenseView:
    return _expense(await budget.get_expense(user.id, expense_id))


@router.patch("/expenses/{expense_id}", response_model=ExpenseView)
async def update_expense(
    expense_id: uuid.UUID,
    body: UpdateExpenseRequest,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> ExpenseView:
    fields = body.model_dump(exclude_unset=True)
    fields = {k: v for k, v in fields.items() if v is not None or k in _CLEARABLE_EXPENSE}
    return _expense(await budget.update_expense(user.id, expense_id, **fields))


@router.post("/expenses/{expense_id}/archive", response_model=ExpenseView)
async def archive_expense(
    expense_id: uuid.UUID,
    body: ArchiveExpenseRequest,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> ExpenseView:
    return _expense(await budget.archive_expense(user.id, expense_id, body.archived))


# --- budget -----------------------------------------------------------------
@router.get("/programs/{program_id}/budget", response_model=BudgetSummaryView)
async def budget_summary(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> BudgetSummaryView:
    today = datetime.now(UTC).date()
    s = await budget.budget_summary(user.id, program_id, today)
    c = s.commitments
    return BudgetSummaryView(
        program_id=s.program_id,
        targets_version=s.targets_version,
        windows=[BudgetWindowView.model_validate(w) for w in s.windows],
        campaigns=[CampaignBudgetView.model_validate(r) for r in s.campaigns],
        commitments=CommitmentsView(
            committed_gross=c.committed_gross,
            paid_gross=c.paid_gross,
            unpaid_gross=c.unpaid_gross,
            overdue=[_expense(e, today) for e in c.overdue],
            upcoming=[_expense(e, today) for e in c.upcoming],
            upcoming_days=c.upcoming_days,
        ),
    )


# --- targets ----------------------------------------------------------------
@router.get("/programs/{program_id}/targets", response_model=CurrentTargetsView)
async def get_targets(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> CurrentTargetsView:
    return _targets(await budget.get_targets(user.id, program_id))


@router.post("/programs/{program_id}/targets", response_model=CurrentTargetsView)
async def set_targets(
    program_id: uuid.UUID,
    body: SetTargetsRequest,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> CurrentTargetsView:
    cells = [(c.metric, c.period, c.target_value) for c in body.targets]
    return _targets(await budget.set_targets(user.id, program_id, cells, body.note))


@router.get("/programs/{program_id}/targets/history", response_model=list[TargetVersionView])
async def target_history(
    program_id: uuid.UUID,
    user: User = Depends(get_current_user),
    budget: GrowthBudgetUseCase = Depends(get_budget),
) -> list[TargetVersionView]:
    return [
        TargetVersionView(
            version=v.version,
            created_at=v.created_at,
            note=v.note,
            entries=[TargetCellView.model_validate(e) for e in v.entries],
        )
        for v in await budget.target_history(user.id, program_id)
    ]
