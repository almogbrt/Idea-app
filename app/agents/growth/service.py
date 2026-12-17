"""GROWTH 60 service for the `growth` Agent.

Same pattern as `WorkspaceService`: a long-lived singleton (agents are
registered once at startup) that opens a short-lived session per call and
builds the request-scoped GROWTH use cases on it. Leads are addressed by
name, business or phone, never by UUID, because chat commands carry no ids.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.ports.trello_port import TrelloPort
from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.application.use_cases.growth_kpis import Dashboard, GrowthKpiUseCase, KpiFilter
from app.core.exceptions import NotFoundError, ValidationError
from app.domain.growth import (
    GrowthProgram,
    Lead,
    LeadActivity,
    LeadActivityKind,
    LeadFilter,
    LeadStatus,
    ProgramStatus,
)
from app.infrastructure.db.repositories.client_repository import SqlAlchemyClientRepository
from app.infrastructure.db.repositories.growth_budget_repository import (
    SqlAlchemyGrowthBudgetRepository,
)
from app.infrastructure.db.repositories.growth_deals_repository import (
    SqlAlchemyGrowthDealsRepository,
)
from app.infrastructure.db.repositories.growth_repository import SqlAlchemyGrowthRepository
from app.infrastructure.db.repositories.growth_review_repository import (
    SqlAlchemyGrowthReviewRepository,
)
from app.infrastructure.db.repositories.project_repository import SqlAlchemyProjectRepository

MAX_MATCHES = 10


@dataclass(slots=True)
class _Scope:
    session: AsyncSession
    crm: GrowthCrmUseCase
    kpis: GrowthKpiUseCase


class GrowthAgentService:
    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], trello: TrelloPort | None
    ) -> None:
        self._session_factory = session_factory
        self._trello = trello

    @asynccontextmanager
    async def _scope(self) -> AsyncIterator[_Scope]:
        async with self._session_factory() as session:
            growth = SqlAlchemyGrowthRepository(session)
            yield _Scope(
                session=session,
                crm=GrowthCrmUseCase(
                    growth,
                    SqlAlchemyClientRepository(session),
                    SqlAlchemyProjectRepository(session),
                    self._trello,
                ),
                kpis=GrowthKpiUseCase(
                    growth,
                    SqlAlchemyGrowthDealsRepository(session),
                    SqlAlchemyGrowthBudgetRepository(session),
                    SqlAlchemyGrowthReviewRepository(session),
                ),
            )

    async def find_leads(self, user_id: uuid.UUID, query: str) -> tuple[list[Lead], int]:
        query = query.strip()
        if not query:
            raise ValidationError("Give a name, business or phone to search for.")
        async with self._scope() as s:
            page = await s.crm.list_leads(
                user_id, LeadFilter(q=query, unique_only=True), MAX_MATCHES, 0
            )
            return page.items, page.total

    async def log_activity(
        self,
        user_id: uuid.UUID,
        lead_query: str,
        kind: LeadActivityKind,
        summary: str,
        next_follow_up_at: datetime | None,
    ) -> tuple[Lead, LeadActivity]:
        if not summary.strip():
            raise ValidationError("The activity summary is empty.")
        async with self._scope() as s:
            lead = await self._resolve(s, user_id, lead_query)
            if next_follow_up_at is None:
                activity = await s.crm.add_activity(
                    user_id, lead.id, kind=kind, summary=summary.strip()
                )
            else:
                activity = await s.crm.add_activity(
                    user_id,
                    lead.id,
                    kind=kind,
                    summary=summary.strip(),
                    next_follow_up_at=next_follow_up_at,
                )
            await s.session.commit()
            return lead, activity

    async def change_status(
        self,
        user_id: uuid.UUID,
        lead_query: str,
        status: LeadStatus,
        note: str | None,
        reason: str | None,
    ) -> tuple[LeadStatus, Lead]:
        async with self._scope() as s:
            lead = await self._resolve(s, user_id, lead_query)
            updated = await s.crm.change_status(user_id, lead.id, status, note=note, reason=reason)
            await s.session.commit()
            return lead.status, updated

    async def open_follow_up(self, user_id: uuid.UUID, lead_query: str) -> tuple[Lead, bool]:
        """Returns the lead and whether a new Trello card was opened."""
        async with self._scope() as s:
            lead = await self._resolve(s, user_id, lead_query)
            existed = lead.trello_card_id is not None
            updated = await s.crm.ensure_follow_up_card(user_id, lead.id)
            await s.session.commit()
            return updated, not existed

    async def dashboard(
        self, user_id: uuid.UUID, program_name: str | None, period: str | None
    ) -> Dashboard:
        async with self._scope() as s:
            program = await self._program(s, user_id, program_name)
            return await s.kpis.dashboard(user_id, program.id, KpiFilter(period=period))

    @staticmethod
    async def _program(s: _Scope, user_id: uuid.UUID, name: str | None) -> GrowthProgram:
        programs = await s.crm.list_programs(user_id)
        if name:
            needle = name.strip().casefold()
            matches = [p for p in programs if needle in p.name.casefold()]
        else:
            matches = [p for p in programs if p.status is ProgramStatus.ACTIVE]
        if not matches:
            raise NotFoundError("No matching GROWTH program.", details={"program": name or ""})
        if len(matches) > 1:
            names = ", ".join(p.name for p in matches)
            raise ValidationError(f"Several programs match: {names}. Which one?")
        return matches[0]

    @staticmethod
    async def _resolve(s: _Scope, user_id: uuid.UUID, query: str) -> Lead:
        query = query.strip()
        if not query:
            raise ValidationError("Say which lead (name, business or phone).")
        page = await s.crm.list_leads(user_id, LeadFilter(q=query, unique_only=True), 5, 0)
        if not page.items:
            raise NotFoundError("No lead matches.", details={"lead": query})
        exact = [lead for lead in page.items if lead.name.casefold() == query.casefold()]
        if len(exact) == 1:
            return exact[0]
        if page.total > 1:
            names = ", ".join(
                f"{lead.name} ({lead.business_name})" if lead.business_name else lead.name
                for lead in page.items
            )
            raise ValidationError(f"Several leads match: {names}. Which one?")
        return page.items[0]
