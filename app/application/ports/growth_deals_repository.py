from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import date
from decimal import Decimal
from typing import Any

from app.domain.growth_deals import (
    Deal,
    DealCost,
    DealFilter,
    PaymentLink,
    PaymentScheduleItem,
    PaymentSource,
    Service,
)


class GrowthDealsRepositoryPort(ABC):
    """Persistence for GROWTH stage 2. Every method is scoped to `user_id`;
    rows of another user behave as missing (None / NotFoundError)."""

    # --- service catalog ----------------------------------------------------
    @abstractmethod
    async def list_services(self, user_id: uuid.UUID, include_inactive: bool) -> list[Service]: ...

    @abstractmethod
    async def get_service(self, user_id: uuid.UUID, service_id: uuid.UUID) -> Service | None: ...

    @abstractmethod
    async def get_service_by_code(self, user_id: uuid.UUID, code: str) -> Service | None: ...

    @abstractmethod
    async def create_service(self, user_id: uuid.UUID, **fields: Any) -> Service: ...

    @abstractmethod
    async def update_service(
        self, user_id: uuid.UUID, service_id: uuid.UUID, **fields: Any
    ) -> Service: ...

    # --- deals --------------------------------------------------------------
    @abstractmethod
    async def create_deal(self, user_id: uuid.UUID, **fields: Any) -> Deal: ...

    @abstractmethod
    async def get_deal(self, user_id: uuid.UUID, deal_id: uuid.UUID) -> Deal | None: ...

    @abstractmethod
    async def update_deal(self, user_id: uuid.UUID, deal_id: uuid.UUID, **fields: Any) -> Deal: ...

    @abstractmethod
    async def list_deals(
        self, user_id: uuid.UUID, deal_filter: DealFilter, limit: int, offset: int
    ) -> tuple[list[Deal], int]: ...

    @abstractmethod
    async def count_deals_for_client(self, user_id: uuid.UUID, client_id: uuid.UUID) -> int: ...

    # --- schedule -----------------------------------------------------------
    @abstractmethod
    async def list_schedule(self, deal_ids: list[uuid.UUID]) -> list[PaymentScheduleItem]: ...

    @abstractmethod
    async def replace_schedule(
        self, deal_id: uuid.UUID, items: list[tuple[date, Decimal, str | None]]
    ) -> list[PaymentScheduleItem]: ...

    # --- payment links ------------------------------------------------------
    @abstractmethod
    async def list_links(
        self, user_id: uuid.UUID, deal_ids: list[uuid.UUID], include_archived: bool = True
    ) -> list[PaymentLink]: ...

    @abstractmethod
    async def get_link(self, user_id: uuid.UUID, link_id: uuid.UUID) -> PaymentLink | None: ...

    @abstractmethod
    async def links_for_external(
        self, user_id: uuid.UUID, source: PaymentSource, external_ids: list[str]
    ) -> list[PaymentLink]:
        """Active (not archived) links of the given external documents."""

    @abstractmethod
    async def create_link(self, user_id: uuid.UUID, **fields: Any) -> PaymentLink: ...

    @abstractmethod
    async def update_link(
        self, user_id: uuid.UUID, link_id: uuid.UUID, **fields: Any
    ) -> PaymentLink: ...

    # --- costs --------------------------------------------------------------
    @abstractmethod
    async def list_costs(self, deal_ids: list[uuid.UUID]) -> list[DealCost]: ...

    @abstractmethod
    async def add_cost(self, deal_id: uuid.UUID, **fields: Any) -> DealCost: ...

    @abstractmethod
    async def delete_cost(self, deal_id: uuid.UUID, cost_id: uuid.UUID) -> None: ...
