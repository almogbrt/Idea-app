"""Bridges Trello cards into My Day.

Trello is the source of truth for tasks. My Day still needs a local row per
picked task (deliverable, next step, focus sessions all reference it), so
picking a card creates — or refreshes — a mirrored task linked by card id.
Finishing that task marks the card complete back in Trello.
"""

from __future__ import annotations

import uuid

from app.application.ports.task_repository import TaskRepositoryPort
from app.application.ports.trello_port import TrelloPort
from app.core.exceptions import ExternalServiceError, NotFoundError
from app.core.logging import get_logger
from app.domain.entities import Task

logger = get_logger(__name__)


class TrelloTasksUseCase:
    def __init__(self, task_repository: TaskRepositoryPort, trello: TrelloPort) -> None:
        self._tasks = task_repository
        self._trello = trello

    async def ensure_task_for_card(self, user_id: uuid.UUID, card_id: str) -> Task:
        card = await self._trello.get_card(card_id)
        if card is None:
            raise NotFoundError("Trello card not found", details={"card_id": card_id})

        existing = await self._tasks.get_by_trello_card_id(user_id, card.id)
        if existing is not None:
            if existing.title != card.name or existing.due_at != card.due:
                return await self._tasks.sync_from_trello(existing.id, card.name, card.due)
            return existing

        return await self._tasks.create(user_id, card.name, due_at=card.due, trello_card_id=card.id)

    async def complete_linked_card(self, task: Task) -> bool:
        """Best-effort: the task is already done locally, so a Trello hiccup
        (or a read-only token) must not fail the user's "done" click."""
        if not task.trello_card_id:
            return False
        try:
            return await self._trello.complete_card(task.trello_card_id)
        except ExternalServiceError:
            logger.warning("trello.complete_card_failed", task_id=str(task.id))
            return False
