from __future__ import annotations

import uuid
from datetime import date
from enum import StrEnum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.ports.growth_review_repository import GrowthReviewRepositoryPort
from app.core.exceptions import NotFoundError
from app.domain.growth_kpi import Checkpoint, GrowthReview, ReviewDecision, ReviewStatus
from app.infrastructure.db.models import GrowthReviewModel


def _db_values(fields: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in fields.items():
        if isinstance(value, StrEnum):
            value = value.value
        elif key == "decisions":
            value = [
                {
                    "decision": d.decision,
                    "owner": d.owner,
                    "due_date": d.due_date.isoformat() if d.due_date else None,
                }
                for d in value
            ]
        out[key] = value
    return out


class SqlAlchemyGrowthReviewRepository(GrowthReviewRepositoryPort):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_review(self, user_id: uuid.UUID, **fields: Any) -> GrowthReview:
        row = GrowthReviewModel(user_id=user_id, **_db_values(fields))
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return _review(row)

    async def get_review(self, user_id: uuid.UUID, review_id: uuid.UUID) -> GrowthReview | None:
        row = await self._session.get(GrowthReviewModel, review_id)
        if row is None or row.user_id != user_id:
            return None
        return _review(row)

    async def update_review(
        self, user_id: uuid.UUID, review_id: uuid.UUID, **fields: Any
    ) -> GrowthReview:
        row = await self._session.get(GrowthReviewModel, review_id)
        if row is None or row.user_id != user_id:
            raise NotFoundError("Review not found", details={"id": str(review_id)})
        for key, value in _db_values(fields).items():
            setattr(row, key, value)
        await self._session.flush()
        await self._session.refresh(row)
        return _review(row)

    async def list_reviews(self, user_id: uuid.UUID, program_id: uuid.UUID) -> list[GrowthReview]:
        m = GrowthReviewModel
        stmt = (
            select(m)
            .where(m.user_id == user_id, m.program_id == program_id)
            .order_by(m.week_start.desc())
        )
        return [_review(r) for r in (await self._session.scalars(stmt)).all()]


def _review(row: GrowthReviewModel) -> GrowthReview:
    return GrowthReview(
        id=row.id,
        user_id=row.user_id,
        program_id=row.program_id,
        week_start=row.week_start,
        week_end=row.week_end,
        day_index=row.day_index,
        checkpoint=Checkpoint(row.checkpoint),
        metrics=dict(row.metrics or {}),
        targets_version=row.targets_version,
        status=ReviewStatus(row.status),
        decisions=[
            ReviewDecision(
                decision=str(d.get("decision", "")),
                owner=d.get("owner"),
                due_date=date.fromisoformat(d["due_date"]) if d.get("due_date") else None,
            )
            for d in (row.decisions or [])
        ],
        created_at=row.created_at,
        updated_at=row.updated_at,
        conclusions=row.conclusions,
        finalized_at=row.finalized_at,
    )
