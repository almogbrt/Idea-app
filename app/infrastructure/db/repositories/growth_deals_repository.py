from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.growth_deals_repository import GrowthDealsRepositoryPort
from app.core.exceptions import NotFoundError
from app.domain.growth import LeadSource
from app.domain.growth_deals import (
    Deal,
    DealCost,
    DealCostKind,
    DealFilter,
    DealStatus,
    PaymentLink,
    PaymentLinkKind,
    PaymentScheduleItem,
    PaymentSource,
    Service,
    ServiceBilling,
)
from app.infrastructure.db.models import (
    DealCostModel,
    DealModel,
    DealPaymentScheduleModel,
    GrowthServiceModel,
    PaymentLinkModel,
)


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _db_values(fields: dict[str, Any]) -> dict[str, Any]:
    return {k: (v.value if isinstance(v, StrEnum) else v) for k, v in fields.items()}


class SqlAlchemyGrowthDealsRepository(GrowthDealsRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # --- service catalog ----------------------------------------------------
    async def list_services(self, user_id: uuid.UUID, include_inactive: bool) -> list[Service]:
        stmt = select(GrowthServiceModel).where(GrowthServiceModel.user_id == user_id)
        if not include_inactive:
            stmt = stmt.where(GrowthServiceModel.is_active.is_(True))
        stmt = stmt.order_by(GrowthServiceModel.created_at, GrowthServiceModel.name)
        return [_service(r) for r in (await self._session.scalars(stmt)).all()]

    async def get_service(self, user_id: uuid.UUID, service_id: uuid.UUID) -> Service | None:
        row = await self._owned(GrowthServiceModel, user_id, service_id)
        return _service(row) if row else None

    async def get_service_by_code(self, user_id: uuid.UUID, code: str) -> Service | None:
        stmt = select(GrowthServiceModel).where(
            GrowthServiceModel.user_id == user_id, GrowthServiceModel.code == code
        )
        row = await self._session.scalar(stmt)
        return _service(row) if row else None

    async def create_service(self, user_id: uuid.UUID, **fields: Any) -> Service:
        row = GrowthServiceModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _service(row)

    async def update_service(
        self, user_id: uuid.UUID, service_id: uuid.UUID, **fields: Any
    ) -> Service:
        row = await self._owned_or_raise(GrowthServiceModel, user_id, service_id, "Service")
        for key, value in _db_values(fields).items():
            setattr(row, key, value)
        await self._session.flush()
        await self._session.refresh(row)
        return _service(row)

    # --- deals --------------------------------------------------------------
    async def create_deal(self, user_id: uuid.UUID, **fields: Any) -> Deal:
        row = DealModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _deal(row)

    async def get_deal(self, user_id: uuid.UUID, deal_id: uuid.UUID) -> Deal | None:
        row = await self._owned(DealModel, user_id, deal_id)
        return _deal(row) if row else None

    async def update_deal(self, user_id: uuid.UUID, deal_id: uuid.UUID, **fields: Any) -> Deal:
        row = await self._owned_or_raise(DealModel, user_id, deal_id, "Deal")
        for key, value in _db_values(fields).items():
            setattr(row, key, value)
        await self._session.flush()
        await self._session.refresh(row)
        return _deal(row)

    async def list_deals(
        self, user_id: uuid.UUID, deal_filter: DealFilter, limit: int, offset: int
    ) -> tuple[list[Deal], int]:
        f = deal_filter
        conditions: list[Any] = [DealModel.user_id == user_id]
        if not f.include_archived:
            conditions.append(DealModel.archived_at.is_(None))
        if f.statuses:
            conditions.append(DealModel.status.in_([s.value for s in f.statuses]))
        for column, value in (
            (DealModel.client_id, f.client_id),
            (DealModel.lead_id, f.lead_id),
            (DealModel.program_id, f.program_id),
            (DealModel.service_id, f.service_id),
            (DealModel.campaign_id, f.campaign_id),
        ):
            if value is not None:
                conditions.append(column == value)
        if f.closed_from is not None:
            conditions.append(func.date(DealModel.closed_at) >= f.closed_from)
        if f.closed_to is not None:
            conditions.append(func.date(DealModel.closed_at) <= f.closed_to)
        if f.q:
            pattern = f"%{_escape_like(f.q.strip())}%"
            conditions.append(
                or_(
                    DealModel.title.ilike(pattern, escape="\\"),
                    DealModel.notes.ilike(pattern, escape="\\"),
                )
            )
        total = await self._session.scalar(
            select(func.count()).select_from(DealModel).where(*conditions)
        )
        stmt = (
            select(DealModel)
            .where(*conditions)
            .order_by(DealModel.created_at.desc(), DealModel.id)
            .limit(limit)
            .offset(offset)
        )
        rows = (await self._session.scalars(stmt)).all()
        return [_deal(r) for r in rows], int(total or 0)

    async def count_deals_for_client(self, user_id: uuid.UUID, client_id: uuid.UUID) -> int:
        stmt = (
            select(func.count())
            .select_from(DealModel)
            .where(DealModel.user_id == user_id, DealModel.client_id == client_id)
        )
        return int(await self._session.scalar(stmt) or 0)

    # --- schedule -----------------------------------------------------------
    async def list_schedule(self, deal_ids: list[uuid.UUID]) -> list[PaymentScheduleItem]:
        if not deal_ids:
            return []
        stmt = (
            select(DealPaymentScheduleModel)
            .where(DealPaymentScheduleModel.deal_id.in_(deal_ids))
            .order_by(DealPaymentScheduleModel.due_date, DealPaymentScheduleModel.id)
        )
        return [_schedule(r) for r in (await self._session.scalars(stmt)).all()]

    async def replace_schedule(
        self, deal_id: uuid.UUID, items: list[tuple[date, Decimal, str | None]]
    ) -> list[PaymentScheduleItem]:
        await self._session.execute(
            delete(DealPaymentScheduleModel).where(DealPaymentScheduleModel.deal_id == deal_id)
        )
        for due_date, amount_net, description in items:
            self._session.add(
                DealPaymentScheduleModel(
                    deal_id=deal_id,
                    due_date=due_date,
                    amount_net=amount_net,
                    description=description,
                )
            )
        await self._session.flush()
        return await self.list_schedule([deal_id])

    # --- payment links ------------------------------------------------------
    async def list_links(
        self, user_id: uuid.UUID, deal_ids: list[uuid.UUID], include_archived: bool = True
    ) -> list[PaymentLink]:
        if not deal_ids:
            return []
        stmt = select(PaymentLinkModel).where(
            PaymentLinkModel.user_id == user_id, PaymentLinkModel.deal_id.in_(deal_ids)
        )
        if not include_archived:
            stmt = stmt.where(PaymentLinkModel.archived_at.is_(None))
        stmt = stmt.order_by(PaymentLinkModel.paid_at, PaymentLinkModel.created_at)
        return [_link(r) for r in (await self._session.scalars(stmt)).all()]

    async def get_link(self, user_id: uuid.UUID, link_id: uuid.UUID) -> PaymentLink | None:
        row = await self._owned(PaymentLinkModel, user_id, link_id)
        return _link(row) if row else None

    async def links_for_external(
        self, user_id: uuid.UUID, source: PaymentSource, external_ids: list[str]
    ) -> list[PaymentLink]:
        if not external_ids:
            return []
        stmt = select(PaymentLinkModel).where(
            PaymentLinkModel.user_id == user_id,
            PaymentLinkModel.source == source.value,
            PaymentLinkModel.external_id.in_(external_ids),
        )
        return [_link(r) for r in (await self._session.scalars(stmt)).all()]

    async def create_link(self, user_id: uuid.UUID, **fields: Any) -> PaymentLink:
        row = PaymentLinkModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _link(row)

    async def update_link(
        self, user_id: uuid.UUID, link_id: uuid.UUID, **fields: Any
    ) -> PaymentLink:
        row = await self._owned_or_raise(PaymentLinkModel, user_id, link_id, "Payment")
        for key, value in _db_values(fields).items():
            setattr(row, key, value)
        await self._session.flush()
        await self._session.refresh(row)
        return _link(row)

    # --- costs --------------------------------------------------------------
    async def list_costs(self, deal_ids: list[uuid.UUID]) -> list[DealCost]:
        if not deal_ids:
            return []
        stmt = (
            select(DealCostModel)
            .where(DealCostModel.deal_id.in_(deal_ids))
            .order_by(DealCostModel.created_at, DealCostModel.id)
        )
        return [_cost(r) for r in (await self._session.scalars(stmt)).all()]

    async def add_cost(self, deal_id: uuid.UUID, **fields: Any) -> DealCost:
        row = DealCostModel(deal_id=deal_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _cost(row)

    async def delete_cost(self, deal_id: uuid.UUID, cost_id: uuid.UUID) -> None:
        row = await self._session.get(DealCostModel, cost_id)
        if row is None or row.deal_id != deal_id:
            raise NotFoundError("Cost not found", details={"id": str(cost_id)})
        await self._session.delete(row)
        await self._session.flush()

    # --- helpers ------------------------------------------------------------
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


def _service(row: GrowthServiceModel) -> Service:
    return Service(
        id=row.id,
        user_id=row.user_id,
        code=row.code,
        name=row.name,
        list_price_net=Decimal(row.list_price_net) if row.list_price_net is not None else None,
        billing=ServiceBilling(row.billing),
        default_months=row.default_months,
        is_active=row.is_active,
        created_at=row.created_at,
    )


def _deal(row: DealModel) -> Deal:
    return Deal(
        id=row.id,
        user_id=row.user_id,
        client_id=row.client_id,
        title=row.title,
        price_net=Decimal(row.price_net),
        vat_rate=Decimal(row.vat_rate),
        status=DealStatus(row.status),
        created_at=row.created_at,
        updated_at=row.updated_at,
        lead_id=row.lead_id,
        project_id=row.project_id,
        program_id=row.program_id,
        service_id=row.service_id,
        campaign_id=row.campaign_id,
        source=LeadSource(row.source) if row.source else None,
        expected_close_date=row.expected_close_date,
        closed_at=row.closed_at,
        payment_terms=row.payment_terms,
        cancelled_at=row.cancelled_at,
        cancel_reason=row.cancel_reason,
        notes=row.notes,
        trello_card_id=row.trello_card_id,
        archived_at=row.archived_at,
    )


def _schedule(row: DealPaymentScheduleModel) -> PaymentScheduleItem:
    return PaymentScheduleItem(
        id=row.id,
        deal_id=row.deal_id,
        due_date=row.due_date,
        amount_net=Decimal(row.amount_net),
        description=row.description,
    )


def _link(row: PaymentLinkModel) -> PaymentLink:
    return PaymentLink(
        id=row.id,
        user_id=row.user_id,
        deal_id=row.deal_id,
        kind=PaymentLinkKind(row.kind),
        source=PaymentSource(row.source),
        amount_gross=Decimal(row.amount_gross),
        amount_net=Decimal(row.amount_net),
        paid_at=row.paid_at,
        created_at=row.created_at,
        schedule_item_id=row.schedule_item_id,
        external_id=row.external_id,
        document_type=row.document_type,
        document_number=row.document_number,
        reference=row.reference,
        reconciled_with_id=row.reconciled_with_id,
        archived_at=row.archived_at,
    )


def _cost(row: DealCostModel) -> DealCost:
    return DealCost(
        id=row.id,
        deal_id=row.deal_id,
        kind=DealCostKind(row.kind),
        amount_net=Decimal(row.amount_net),
        created_at=row.created_at,
        hours=Decimal(row.hours) if row.hours is not None else None,
        hourly_value=Decimal(row.hourly_value) if row.hourly_value is not None else None,
        description=row.description,
    )
