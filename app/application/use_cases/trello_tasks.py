"""Bridges Trello cards into My Day.

Trello is the source of truth for tasks. My Day still needs a local row per
picked task (deliverable, next step, focus sessions all reference it), so
picking a card creates — or refreshes — a mirrored task linked by card id.
Finishing that task marks the card complete back in Trello.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from app.application.ports.task_repository import TaskRepositoryPort
from app.application.ports.trello_port import TrelloPort
from app.core.exceptions import ExternalServiceError, NotFoundError
from app.core.logging import get_logger
from app.domain.entities import Task, TaskStatus

logger = get_logger(__name__)

_TASK_LIST_NAMES = {"TO-DO", "TODO", "TO DO"}


class TrelloTasksUseCase:
    def __init__(self, task_repository: TaskRepositoryPort, trello: TrelloPort) -> None:
        self._tasks = task_repository
        self._trello = trello

    async def ensure_task_for_card(self, user_id: uuid.UUID, card_id: str) -> Task:
        card = await self._trello.get_card(card_id)
        if card is None:
            raise NotFoundError("Trello card not found")
        existing = await self._tasks.get_by_trello_card_id(user_id, card_id)
        if existing is not None:
            existing.title = card.name
            existing.due_at = card.due
            existing.updated_at = datetime.now(existing.updated_at.tzinfo)
            return await self._tasks.update(existing)
        now = datetime.now(timezone.utc); task = Task(id=uuid.uuid4(), user_id=user_id, project_id=None, title=card.name, status=TaskStatus.OPEN, created_at=now, updated_at=now, due_at=card.due, trello_card_id=card_id)
        return await self._tasks.add(task)

    async def create_card_task(self, user_id: uuid.UUID, title: str, due_at: datetime | None = None) -> Task:
        todo_list_id = await self._trello.get_todo_list_id()
        if todo_list_id is None:
            raise ExternalServiceError("Trello TO-DO list not found")
        card = await self._trello.create_card(todo_list_id, title, due_at)
        if card is None:
            raise ExternalServiceError("Trello card creation failed")
        now = datetime.now(timezone.utc); task = Task(id=uuid.uuid4(), user_id=user_id, project_id=None, title=title, status=TaskStatus.OPEN, created_at=now, updated_at=now, due_at=due_at, trello_card_id=card.id)
        return await self._tasks.add(task)

    async def complete_linked_card(self, task: Task) -> bool:
        if not task.trello_card_id:
            return False
        if not await self._is_task_card(task.trello_card_id):
            return False
        try:
            ok = await self._trello.complete_card(task.trello_card_id)
        except Exception:
            logger.warning("trello.complete_card_failed", card_id=task.trello_card_id)
            return False
        await self._complete_matching_checklist_item(task)
        return ok

    async def delete_linked_card(self, task: Task) -> bool:
        if not task.trello_card_id:
            return False
        if not await self._is_task_card(task.trello_card_id):
            return False
        try:
            return await self._trello.delete_card(task.trello_card_id)
        except Exception:
            logger.warning("trello.delete_card_failed", card_id=task.trello_card_id)
            return False

    async def _is_task_card(self, card_id: str) -> bool:
        try:
            board = await self._trello.get_board()
        except Exception:
            logger.warning("trello.card_list_check_failed", card_id=card_id)
            return False
        if board is None:
            logger.warning("trello.card_list_check_failed", card_id=card_id)
            return False
        for trello_list in board.lists:
            if any(card.id == card_id for card in trello_list.cards):
                if trello_list.name.strip().upper() in _TASK_LIST_NAMES:
                    return True
                logger.info("trello.linked_card_not_a_task_card", card_id=card_id, list_name=trello_list.name)
                return False
        logger.info("trello.linked_card_not_a_task_card", card_id=card_id, list_name=None)
        return False

    async def _complete_matching_checklist_item(self, task) -> None:
        try:
            title = getattr(task, "title", "") or ""
            name = title.split(": ", 1)[1] if ": " in title else ""
            due_at = getattr(task, "due_at", None)
            if not name or due_at is None:
                return
            item_name = name + due_at.strftime(" · %d.%m.%Y")
            board = await self._trello.get_board()
            if board is None:
                return
            for trello_list in board.lists:
                if trello_list.name.strip().upper() in _TASK_LIST_NAMES:
                    continue
                for card in trello_list.cards:
                    full = card if getattr(card, "checklists", None) else await self._trello.get_card(card.id)
                    if full is None:
                        continue
                    for checklist in getattr(full, "checklists", []) or []:
                        for item in getattr(checklist, "items", []) or []:
                            if item.name == item_name and getattr(item, "state", "") != "complete":
                                await self._trello.complete_checklist_item(full.id, item.id)
                                return
        except Exception:
            logger.warning("trello.checklist_sync_failed", task_id=str(getattr(task, "id", "")))
