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

    async def create_card_task(self, user_id: uuid.UUID, title: str, due_at=None) -> Task | None:
        """Quick-add: create the card on the board (TO-DO list when present)
        so it shows on the board and in the My Day picker, linked to a task."""
        board = await self._trello.get_board()
        if board is None or not board.lists:
            return None
        target = next(
            (lst for lst in board.lists if lst.name.strip().lower() in {"to-do", "todo", "to do"}),
            board.lists[0],
        )
        card = await self._trello.create_card(target.id, title)
        task = await self.ensure_task_for_card(user_id, card.id)
        if due_at is not None and task.due_at != due_at:
            task = await self._tasks.sync_from_trello(task.id, card.name, due_at)
        return task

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
            return await self._complete_all(task) if await self._is_task_card(task.trello_card_id) else False
        except ExternalServiceError:
            logger.warning("trello.complete_card_failed", task_id=str(task.id))
            return False

    async def delete_linked_card(self, task: Task) -> bool:
        if not task.trello_card_id:
            return False
        try:
            if await self._is_task_card(task.trello_card_id) and await self._trello.delete_card(task.trello_card_id):
                return True
        except Exception as exc:
            if "(404)" in str(exc):
                return True
            logger.warning("trello.delete_card_failed", task_id=str(task.id), error=str(exc))
        try:
            return await self._trello.archive_card(task.trello_card_id) if await self._is_task_card(task.trello_card_id) else False
        except Exception as exc:
            logger.warning("trello.archive_card_fallback_failed", task_id=str(task.id), error=str(exc))
            return False
    async def _is_task_card(self, card_id: str) -> bool:
        # True only for a card currently in the TO-DO list. A linked
        # card may be a client/project card; completing or deleting it
        # would destroy that card. Any doubt means False.
        try:
            board = await self._trello.get_board()
        except Exception as exc:
            logger.warning("trello.card_list_check_failed", card_id=card_id, error=str(exc))
            return False
        if board is None:
            return False
        for trello_list in board.lists:
            if trello_list.name.strip().lower() not in {"to-do", "todo", "to do"}:
                continue
            if any(card.id == card_id for card in getattr(trello_list, "cards", []) or []):
                return True
        logger.info("trello.linked_card_not_a_task_card", card_id=card_id)
        return False
        async def _complete_all(self, task):
            ok = await self._trello.complete_card(task.trello_card_id)
            await self._complete_matching_checklist_item(task)
            return ok

        async def _complete_matching_checklist_item(self, task):
            # Dated client task: title is "<client>: <name>" and the client
            # card checklist item is "<name> · DD.MM.YYYY". Mark only that
            # item done; never touch the client card itself.
            try:
                if ": " not in (getattr(task, "title", "") or "") or getattr(task, "due_at", None) is None:
                    return
                item_name = task.title.split(": ", 1)[1] + task.due_at.strftime(" · %d.%m.%Y")
                board = await self._trello.get_board()
                if board is None:
                    return
                for trello_list in board.lists:
                    if trello_list.name.strip().lower() in {"to-do", "todo", "to do"}:
                        continue
                    for card in getattr(trello_list, "cards", []) or []:
                        card = card if getattr(card, "checklists", None) else (await self._trello.get_card(card.id) or card); checklists = getattr(card, "checklists", []) or []; checklists = checklists
                            for item in [i for c in checklists for i in (getattr(c, "items", []) or [])]:
                                if item.name == item_name and getattr(item, "state", "") != "complete":
                                    await self._trello.complete_checklist_item(card.id, item.id)
                                    return
            except Exception as exc:
                logger.warning("trello.checklist_sync_failed", task_id=str(getattr(task, "id", "")), error=str(exc))
