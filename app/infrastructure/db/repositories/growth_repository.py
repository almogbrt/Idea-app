from __future__ import annotations

import re
import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any, TypeVar

from sqlalchemy import Select, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.growth_repository import GrowthRepositoryPort
from app.core.exceptions import ConflictError, NotFoundError
from app.domain.growth import (
    Campaign,
    CampaignChannel,
    CampaignStatus,
    GrowthProgram,
    Lead,
    LeadActivity,
    LeadActivityKind,
    LeadFilter,
    LeadPage,
    LeadQuality,
    LeadSource,
    LeadStatus,
    LeadStatusChange,
    ProgramStatus,
)
from app.infrastructure.db.models import (
    CampaignModel,
    DealModel,
    GrowthProgramModel,
    GrowthReviewModel,
    GrowthTargetModel,
    LeadActivityModel,
    LeadModel,
    LeadStatusChangeModel,
    MarketingExpenseModel,
)

_NON_DIGITS = re.compile(r"\D")
_S = TypeVar("_S", bound=Select)  # type: ignore[type-arg]


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class SqlAlchemyGrowthRepository(GrowthRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- programs ----------------------------------------------------------
    async def create_program(self, user_id: uuid.UUID, **fields: Any) -> GrowthProgram:
        row = GrowthProgramModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _program(row)

    async def list_programs(self, user_id: uuid.UUID) -> list[GrowthProgram]:
        stmt = (
            select(GrowthProgramModel)
            .where(GrowthProgramModel.user_id == user_id)
            .order_by(GrowthProgramModel.start_date.desc())
        )
        return [_program(row) for row in (await self._session.scalars(stmt)).all()]

    async def get_program(
        self, user_id: uuid.UUID, program_id: uuid.UUID
    ) -> GrowthProgram | None:
        row = await self._owned(GrowthProgramModel, user_id, program_id)
        return _program(row) if row else None

    async def update_program(
        self, user_id: uuid.UUID, program_id: uuid.UUID, **fields: Any
    ) -> GrowthProgram:
        row = await self._owned_or_raise(GrowthProgramModel, user_id, program_id, "Program")
        _apply(row, fields)
        await self._session.flush()
        await self._session.refresh(row)
        return _program(row)

    async def delete_program_if_empty(self, user_id: uuid.UUID, program_id: uuid.UUID) -> None:
        row = await self._owned_or_raise(GrowthProgramModel, user_id, program_id, "Program")
        # Active expenses can't exist without a program (and would vanish from
        # the budget), so they block. Archived ones were already taken out of
        # the budget, so they go with the program.
        expenses = await self._session.scalar(
            select(func.count())
            .select_from(MarketingExpenseModel)
            .where(
                MarketingExpenseModel.program_id == program_id,
                MarketingExpenseModel.archived_at.is_(None),
            )
        )
        if expenses:
            raise ConflictError(
                f"אי אפשר למחוק את התוכנית, כי רשומות בה {expenses} הוצאות פעילות. "
                "אפשר להעביר אותן לארכיון ואז למחוק, או לסמן את התוכנית כסגורה.",
                details={"program_id": str(program_id)},
            )
        await self._session.execute(
            delete(MarketingExpenseModel).where(MarketingExpenseModel.program_id == program_id)
        )
        # Leads and deals are business records: they stay, just without a
        # program (and without the program's campaigns).
        campaign_ids = select(CampaignModel.id).where(CampaignModel.program_id == program_id)
        detach: list[Any] = [LeadModel, DealModel]
        for model in detach:
            await self._session.execute(
                update(model)
                .where(model.campaign_id.in_(campaign_ids))
                .values(campaign_id=None)
                .execution_options(synchronize_session=False)
            )
            await self._session.execute(
                update(model)
                .where(model.program_id == program_id)
                .values(program_id=None)
                .execution_options(synchronize_session=False)
            )
        # Setup (campaigns, targets, weekly reviews) goes with the program.
        setup: list[Any] = [GrowthTargetModel, GrowthReviewModel, CampaignModel]
        for model in setup:
            await self._session.execute(delete(model).where(model.program_id == program_id))
        await self._session.delete(row)
        await self._session.flush()

    # --- campaigns ---------------------------------------------------------
    async def create_campaign(self, user_id: uuid.UUID, **fields: Any) -> Campaign:
        row = CampaignModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _campaign(row)

    async def list_campaigns(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID | None = None,
        include_archived: bool = False,
    ) -> list[Campaign]:
        stmt = select(CampaignModel).where(CampaignModel.user_id == user_id)
        if program_id is not None:
            stmt = stmt.where(CampaignModel.program_id == program_id)
        if not include_archived:
            stmt = stmt.where(CampaignModel.archived_at.is_(None))
        stmt = stmt.order_by(CampaignModel.created_at.desc())
        return [_campaign(row) for row in (await self._session.scalars(stmt)).all()]

    async def get_campaign(self, user_id: uuid.UUID, campaign_id: uuid.UUID) -> Campaign | None:
        row = await self._owned(CampaignModel, user_id, campaign_id)
        return _campaign(row) if row else None

    async def update_campaign(
        self, user_id: uuid.UUID, campaign_id: uuid.UUID, **fields: Any
    ) -> Campaign:
        row = await self._owned_or_raise(CampaignModel, user_id, campaign_id, "Campaign")
        _apply(row, fields)
        await self._session.flush()
        await self._session.refresh(row)
        return _campaign(row)

    # --- leads -------------------------------------------------------------
    async def create_lead(self, user_id: uuid.UUID, **fields: Any) -> Lead:
        row = LeadModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _lead(row)

    async def get_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> Lead | None:
        row = await self._owned(LeadModel, user_id, lead_id)
        return _lead(row) if row else None

    async def update_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID, **fields: Any) -> Lead:
        row = await self._owned_or_raise(LeadModel, user_id, lead_id, "Lead")
        _apply(row, fields)
        await self._session.flush()
        await self._session.refresh(row)
        return _lead(row)

    async def list_leads(
        self, user_id: uuid.UUID, lead_filter: LeadFilter, limit: int, offset: int
    ) -> LeadPage:
        base = _filtered(select(LeadModel), user_id, lead_filter)
        total_stmt = select(func.count()).select_from(base.subquery())
        total = (await self._session.scalar(total_stmt)) or 0
        stmt = base.order_by(LeadModel.received_at.desc(), LeadModel.id).limit(limit).offset(offset)
        rows = (await self._session.scalars(stmt)).all()
        return LeadPage(items=[_lead(row) for row in rows], total=total)

    async def find_leads_by_contact(
        self,
        user_id: uuid.UUID,
        phone_normalized: str | None,
        email: str | None,
        exclude_lead_id: uuid.UUID | None = None,
    ) -> list[Lead]:
        conditions = []
        if phone_normalized:
            conditions.append(LeadModel.phone_normalized == phone_normalized)
        if email:
            conditions.append(LeadModel.email == email)
        if not conditions:
            return []
        stmt = select(LeadModel).where(LeadModel.user_id == user_id, or_(*conditions))
        if exclude_lead_id is not None:
            stmt = stmt.where(LeadModel.id != exclude_lead_id)
        stmt = stmt.order_by(LeadModel.received_at)
        return [_lead(row) for row in (await self._session.scalars(stmt)).all()]

    async def count_leads_by_status(
        self, user_id: uuid.UUID, lead_filter: LeadFilter
    ) -> dict[LeadStatus, int]:
        stmt = _filtered(
            select(LeadModel.status, func.count()).group_by(LeadModel.status),
            user_id,
            lead_filter,
        )
        rows = (await self._session.execute(stmt)).all()
        return {LeadStatus(row[0]): int(row[1]) for row in rows}

    async def statuses_reached(
        self, user_id: uuid.UUID, lead_filter: LeadFilter
    ) -> dict[uuid.UUID, set[LeadStatus]]:
        lead_ids = _filtered(select(LeadModel.id), user_id, lead_filter).subquery()
        stmt = select(LeadStatusChangeModel.lead_id, LeadStatusChangeModel.to_status).where(
            LeadStatusChangeModel.lead_id.in_(select(lead_ids.c.id))
        )
        reached: dict[uuid.UUID, set[LeadStatus]] = {}
        for lead_id, status in (await self._session.execute(stmt)).all():
            reached.setdefault(lead_id, set()).add(LeadStatus(status))
        return reached

    # --- history -----------------------------------------------------------
    async def add_status_change(
        self,
        user_id: uuid.UUID,
        lead_id: uuid.UUID,
        from_status: LeadStatus | None,
        to_status: LeadStatus,
        note: str | None,
    ) -> LeadStatusChange:
        row = LeadStatusChangeModel(
            user_id=user_id,
            lead_id=lead_id,
            from_status=from_status.value if from_status else None,
            to_status=to_status.value,
            note=note,
        )
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _status_change(row)

    async def list_status_changes(
        self, user_id: uuid.UUID, lead_id: uuid.UUID
    ) -> list[LeadStatusChange]:
        stmt = (
            select(LeadStatusChangeModel)
            .where(
                LeadStatusChangeModel.user_id == user_id,
                LeadStatusChangeModel.lead_id == lead_id,
            )
            .order_by(LeadStatusChangeModel.sequence)
        )
        return [_status_change(row) for row in (await self._session.scalars(stmt)).all()]

    async def add_activity(
        self,
        user_id: uuid.UUID,
        *,
        kind: str,
        occurred_at: datetime,
        summary: str,
        lead_id: uuid.UUID | None,
        client_id: uuid.UUID | None,
    ) -> LeadActivity:
        row = LeadActivityModel(
            user_id=user_id,
            kind=kind,
            occurred_at=occurred_at,
            summary=summary,
            lead_id=lead_id,
            client_id=client_id,
        )
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _activity(row)

    async def list_activities_for_leads(
        self, user_id: uuid.UUID, lead_ids: list[uuid.UUID]
    ) -> list[LeadActivity]:
        if not lead_ids:
            return []
        stmt = select(LeadActivityModel).where(
            LeadActivityModel.user_id == user_id, LeadActivityModel.lead_id.in_(lead_ids)
        )
        return [_activity(row) for row in (await self._session.scalars(stmt)).all()]

    async def list_activities(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> list[LeadActivity]:
        stmt = (
            select(LeadActivityModel)
            .where(LeadActivityModel.user_id == user_id, LeadActivityModel.lead_id == lead_id)
            .order_by(LeadActivityModel.occurred_at.desc(), LeadActivityModel.created_at.desc())
        )
        return [_activity(row) for row in (await self._session.scalars(stmt)).all()]

    # --- helpers -----------------------------------------------------------
    async def _owned(self, model: Any, user_id: uuid.UUID, row_id: uuid.UUID) -> Any:
        row = await self._session.get(model, row_id)
        if row is None or row.user_id != user_id:
            return None
        return row

    async def _owned_or_raise(
        self, model: Any, user_id: uuid.UUID, row_id: uuid.UUID, label: str
    ) -> Any:
        row = await self._owned(model, user_id, row_id)
        if row is None:
            raise NotFoundError(f"{label} not found", details={"id": str(row_id)})
        return row


def _filtered(stmt: _S, user_id: uuid.UUID, f: LeadFilter) -> _S:
    stmt = stmt.where(LeadModel.user_id == user_id)
    if not f.include_archived:
        stmt = stmt.where(LeadModel.archived_at.is_(None))
    if f.unique_only:
        stmt = stmt.where(LeadModel.duplicate_of_id.is_(None))
    if f.statuses:
        stmt = stmt.where(LeadModel.status.in_([s.value for s in f.statuses]))
    if f.quality is not None:
        stmt = stmt.where(LeadModel.quality == f.quality.value)
    if f.source is not None:
        stmt = stmt.where(LeadModel.source == f.source.value)
    if f.campaign_id is not None:
        stmt = stmt.where(LeadModel.campaign_id == f.campaign_id)
    if f.program_id is not None:
        stmt = stmt.where(LeadModel.program_id == f.program_id)
    if f.follow_up_due_before is not None:
        stmt = stmt.where(LeadModel.next_follow_up_at <= f.follow_up_due_before)
    if f.received_from is not None:
        stmt = stmt.where(LeadModel.received_at >= f.received_from)
    if f.received_to is not None:
        stmt = stmt.where(LeadModel.received_at < f.received_to)
    if f.q:
        needle = f"%{_escape_like(f.q.strip())}%"
        conditions = [
            LeadModel.name.ilike(needle, escape="\\"),
            LeadModel.business_name.ilike(needle, escape="\\"),
            LeadModel.email.ilike(needle, escape="\\"),
        ]
        digits = _NON_DIGITS.sub("", f.q)
        if len(digits) >= 3:
            # Match on the national part, so "050123" finds "+97250123...".
            national = digits[1:] if digits.startswith("0") else digits
            conditions.append(LeadModel.phone_normalized.like(f"%{national}%"))
        stmt = stmt.where(or_(*conditions))
    return stmt


def _db_values(fields: dict[str, Any]) -> dict[str, Any]:
    """Enums are stored as their plain string values."""
    return {
        key: (value.value if isinstance(value, StrEnum) else value)
        for key, value in fields.items()
    }


def _apply(row: Any, fields: dict[str, Any]) -> None:
    for key, value in _db_values(fields).items():
        setattr(row, key, value)


def _program(row: GrowthProgramModel) -> GrowthProgram:
    return GrowthProgram(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        start_date=row.start_date,
        duration_days=row.duration_days,
        status=ProgramStatus(row.status),
        vat_rate=Decimal(row.vat_rate),
        settings=dict(row.settings or {}),
        notes=row.notes,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _campaign(row: CampaignModel) -> Campaign:
    return Campaign(
        id=row.id,
        user_id=row.user_id,
        program_id=row.program_id,
        name=row.name,
        channel=CampaignChannel(row.channel),
        is_paid=row.is_paid,
        status=CampaignStatus(row.status),
        start_date=row.start_date,
        end_date=row.end_date,
        planned_budget_net=row.planned_budget_net,
        external_ref=row.external_ref,
        archived_at=row.archived_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _lead(row: LeadModel) -> Lead:
    return Lead(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        status=LeadStatus(row.status),
        quality=LeadQuality(row.quality),
        source=LeadSource(row.source),
        received_at=row.received_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
        program_id=row.program_id,
        campaign_id=row.campaign_id,
        client_id=row.client_id,
        duplicate_of_id=row.duplicate_of_id,
        business_name=row.business_name,
        phone_raw=row.phone_raw,
        phone_normalized=row.phone_normalized,
        email=row.email,
        channel=row.channel,
        ad_name=row.ad_name,
        service_interest=row.service_interest,
        potential_value_net=row.potential_value_net,
        last_contact_at=row.last_contact_at,
        next_follow_up_at=row.next_follow_up_at,
        disqualify_reason=row.disqualify_reason,
        lost_reason=row.lost_reason,
        notes=row.notes,
        trello_card_id=row.trello_card_id,
        archived_at=row.archived_at,
    )


def _status_change(row: LeadStatusChangeModel) -> LeadStatusChange:
    return LeadStatusChange(
        id=row.id,
        lead_id=row.lead_id,
        from_status=LeadStatus(row.from_status) if row.from_status else None,
        to_status=LeadStatus(row.to_status),
        changed_at=row.changed_at,
        note=row.note,
    )


def _activity(row: LeadActivityModel) -> LeadActivity:
    return LeadActivity(
        id=row.id,
        user_id=row.user_id,
        kind=LeadActivityKind(row.kind),
        occurred_at=row.occurred_at,
        summary=row.summary,
        created_at=row.created_at,
        lead_id=row.lead_id,
        client_id=row.client_id,
    )
