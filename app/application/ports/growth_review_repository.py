from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any

from app.domain.growth_kpi import GrowthReview


class GrowthReviewRepositoryPort(ABC):
    """Weekly reviews. Scoped to `user_id`; another user's rows are missing."""

    @abstractmethod
    async def create_review(self, user_id: uuid.UUID, **fields: Any) -> GrowthReview: ...

    @abstractmethod
    async def get_review(self, user_id: uuid.UUID, review_id: uuid.UUID) -> GrowthReview | None: ...

    @abstractmethod
    async def update_review(
        self, user_id: uuid.UUID, review_id: uuid.UUID, **fields: Any
    ) -> GrowthReview: ...

    @abstractmethod
    async def list_reviews(self, user_id: uuid.UUID, program_id: uuid.UUID) -> list[GrowthReview]:
        """Newest week first."""
