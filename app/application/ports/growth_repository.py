from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from app.domain.growth import (
    Campaign,
    GrowthProgram,
    Lead,
    LeadActivity,
    LeadFilter,
    LeadPage,
    LeadStatus,
    LeadStatusChange,
)


class GrowthRepositoryPort(ABC):
    """Persistence for the GROWTH CRM. Every read takes the owner's `user_id`
    and returns `None` / nothing for rows that belong to someone else — the
    API turns that into a 404, so other users' rows are never revealed."""

    # --- programs ----------------------------------------------------------
    @abstractmethod
    async def create_program(self, user_id: uuid.UUID, **fields: Any) -> GrowthProgram:
        raise NotImplementedError

    @abstractmethod
    async def list_programs(self, user_id: uuid.UUID) -> list[GrowthProgram]:
        raise NotImplementedError

    @abstractmethod
    async def get_program(
        self, user_id: uuid.UUID, program_id: uuid.UUID
    ) -> GrowthProgram | None:
        raise NotImplementedError

    @abstractmethod
    async def update_program(
        self, user_id: uuid.UUID, program_id: uuid.UUID, **fields: Any
    ) -> GrowthProgram:
        """Only the keys passed are changed."""
        raise NotImplementedError

    @abstractmethod
    async def delete_program_if_empty(self, user_id: uuid.UUID, program_id: uuid.UUID) -> None:
        """Deletes a program with no active expenses, together with its
        campaigns, targets, weekly reviews and archived expenses. Its leads
        and deals stay, detached from the program and its campaigns. Raises
        ConflictError on active expenses."""
        raise NotImplementedError

    # --- campaigns ---------------------------------------------------------
    @abstractmethod
    async def create_campaign(self, user_id: uuid.UUID, **fields: Any) -> Campaign:
        raise NotImplementedError

    @abstractmethod
    async def list_campaigns(
        self,
        user_id: uuid.UUID,
        program_id: uuid.UUID | None = None,
        include_archived: bool = False,
    ) -> list[Campaign]:
        raise NotImplementedError

    @abstractmethod
    async def get_campaign(self, user_id: uuid.UUID, campaign_id: uuid.UUID) -> Campaign | None:
        raise NotImplementedError

    @abstractmethod
    async def update_campaign(
        self, user_id: uuid.UUID, campaign_id: uuid.UUID, **fields: Any
    ) -> Campaign:
        raise NotImplementedError

    # --- leads -------------------------------------------------------------
    @abstractmethod
    async def create_lead(self, user_id: uuid.UUID, **fields: Any) -> Lead:
        raise NotImplementedError

    @abstractmethod
    async def get_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> Lead | None:
        raise NotImplementedError

    @abstractmethod
    async def update_lead(self, user_id: uuid.UUID, lead_id: uuid.UUID, **fields: Any) -> Lead:
        raise NotImplementedError

    @abstractmethod
    async def list_leads(
        self, user_id: uuid.UUID, lead_filter: LeadFilter, limit: int, offset: int
    ) -> LeadPage:
        raise NotImplementedError

    @abstractmethod
    async def find_leads_by_contact(
        self,
        user_id: uuid.UUID,
        phone_normalized: str | None,
        email: str | None,
        exclude_lead_id: uuid.UUID | None = None,
    ) -> list[Lead]:
        """Leads (archived included) sharing the phone or the email."""
        raise NotImplementedError

    @abstractmethod
    async def count_leads_by_status(
        self, user_id: uuid.UUID, lead_filter: LeadFilter
    ) -> dict[LeadStatus, int]:
        raise NotImplementedError

    @abstractmethod
    async def statuses_reached(
        self, user_id: uuid.UUID, lead_filter: LeadFilter
    ) -> dict[uuid.UUID, set[LeadStatus]]:
        """For each lead matching the filter: every status it has ever had."""
        raise NotImplementedError

    # --- history -----------------------------------------------------------
    @abstractmethod
    async def add_status_change(
        self,
        user_id: uuid.UUID,
        lead_id: uuid.UUID,
        from_status: LeadStatus | None,
        to_status: LeadStatus,
        note: str | None,
    ) -> LeadStatusChange:
        raise NotImplementedError

    @abstractmethod
    async def list_status_changes(
        self, user_id: uuid.UUID, lead_id: uuid.UUID
    ) -> list[LeadStatusChange]:
        raise NotImplementedError

    @abstractmethod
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
        raise NotImplementedError

    @abstractmethod
    async def list_activities_for_leads(
        self, user_id: uuid.UUID, lead_ids: list[uuid.UUID]
    ) -> list[LeadActivity]:
        """Every activity of the given leads, for the KPI service."""
        raise NotImplementedError

    @abstractmethod
    async def list_activities(self, user_id: uuid.UUID, lead_id: uuid.UUID) -> list[LeadActivity]:
        raise NotImplementedError
