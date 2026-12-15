"""Trello tools for Edith's chat.

Trello is the single source of truth for tasks: the chat reads the board and
creates, moves, completes and archives cards there. Nothing is ever deleted —
archiving is the strongest action.
"""

from __future__ import annotations

import json
from typing import Any

from app.application.ports.agent_tool import Tool, ToolExecutionContext
from app.application.ports.trello_port import TrelloPort
from app.domain.entities import ToolResult, TrelloBoard, TrelloCard, TrelloList

AGENT_NAME = "trello"

_NOT_CONFIGURED = "Trello is not connected — no API key/token configured."


def _result(name: str, payload: Any, *, error: bool = False) -> ToolResult:
    content = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return ToolResult(tool_call_id="", tool_name=name, content=content, is_error=error)


def _card_json(card: TrelloCard, list_name: str | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": card.id,
        "name": card.name,
        "url": card.url,
        "due": card.due.isoformat() if card.due else None,
        "done": card.due_complete,
        "labels": card.labels,
    }
    if list_name is not None:
        data["list"] = list_name
    open_items = [
        item.name for checklist in card.checklists for item in checklist.items if not item.complete
    ]
    if open_items:
        data["open_checklist_items"] = open_items
    return data


def _norm(text: str) -> str:
    return " ".join(text.replace("–", "-").replace("—", "-").lower().split())


def find_list(board: TrelloBoard, name: str) -> TrelloList | str:
    """The list whose name matches exactly, else the only one containing
    `name`. Returns an error message when there is no single match."""
    wanted = _norm(name)
    exact = [lst for lst in board.lists if _norm(lst.name) == wanted]
    if exact:
        return exact[0]
    partial = [lst for lst in board.lists if wanted and wanted in _norm(lst.name)]
    if len(partial) == 1:
        return partial[0]
    names = ", ".join(lst.name for lst in board.lists)
    if not partial:
        return f"No list named '{name}'. Lists on the board: {names}"
    return f"'{name}' matches several lists ({', '.join(lst.name for lst in partial)})."


def find_card(board: TrelloBoard, card: str) -> tuple[TrelloCard, TrelloList] | str:
    """A card by exact id, exact name, or a name fragment that matches one
    card only. Returns an error message otherwise."""
    for lst in board.lists:
        for c in lst.cards:
            if c.id == card:
                return c, lst
    wanted = _norm(card)
    exact = [(c, lst) for lst in board.lists for c in lst.cards if _norm(c.name) == wanted]
    if len(exact) == 1:
        return exact[0]
    partial = [
        (c, lst) for lst in board.lists for c in lst.cards if wanted and wanted in _norm(c.name)
    ]
    if len(partial) == 1:
        return partial[0]
    if not partial:
        return f"No open card matching '{card}'."
    matches = "; ".join(f"{c.name} [{lst.name}] id={c.id}" for c, lst in partial[:10])
    return f"'{card}' matches several cards — ask which one, or pass its id: {matches}"


class _TrelloTool(Tool):
    agent_name = AGENT_NAME

    def __init__(self, trello: TrelloPort) -> None:
        self._trello = trello

    async def _board(self) -> TrelloBoard | None:
        return await self._trello.get_board()


class GetTrelloBoardTool(_TrelloTool):
    name = "trello_get_board"
    description = (
        "Read the owner's Trello board — the source of truth for all tasks, clients' work "
        "and leads. Returns every list with its open cards (name, due date, labels, open "
        "checklist items). Use it for any question about tasks, what's open, what's due, or "
        "what is pending for a client. Optional `query` keeps only cards (or whole lists) "
        "whose name contains it."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Optional filter, e.g. a client name or a list name.",
            }
        },
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        query = _norm(str(arguments.get("query") or ""))
        lists = []
        for lst in board.lists:
            list_matches = bool(query) and query in _norm(lst.name)
            cards = [
                _card_json(c)
                for c in lst.cards
                if not query or list_matches or query in _norm(c.name)
            ]
            if query and not cards:
                continue
            lists.append({"id": lst.id, "name": lst.name, "cards": cards})
        return _result(self.name, {"board": board.name, "url": board.url, "lists": lists})


class CreateTrelloCardTool(_TrelloTool):
    name = "trello_create_card"
    description = (
        "Create a task as a new card on the Trello board. Every new task goes here — never "
        "anywhere else. Pick the list by name (e.g. 'משימות IDEA', 'TO-DO', 'מעקב לידים'); "
        "if unsure which list, read the board first. Check the board for an existing card "
        "with the same task before creating, to avoid duplicates."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "list_name": {"type": "string", "description": "Target list name (or part of it)."},
            "name": {"type": "string", "description": "Card title — the task itself."},
            "description": {"type": "string", "description": "Optional details."},
            "due": {
                "type": "string",
                "description": "Optional due date-time, ISO 8601 with timezone offset.",
            },
        },
        "required": ["list_name", "name"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        target = find_list(board, str(arguments["list_name"]))
        if isinstance(target, str):
            return _result(self.name, target, error=True)
        card = await self._trello.create_card(
            target.id,
            str(arguments["name"]).strip(),
            str(arguments.get("description") or ""),
            arguments.get("due") or None,
        )
        if card is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        return _result(self.name, {"created": _card_json(card, target.name)})


class MoveTrelloCardTool(_TrelloTool):
    name = "trello_move_card"
    description = (
        "Move a Trello card to another list (e.g. to 'בהשהייה' or 'לקוחות פעילים'). The "
        "card is matched by id or by (part of) its name."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "card": {"type": "string", "description": "Card id or (part of) its name."},
            "list_name": {"type": "string", "description": "Target list name (or part of it)."},
        },
        "required": ["card", "list_name"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        found = find_card(board, str(arguments["card"]))
        if isinstance(found, str):
            return _result(self.name, found, error=True)
        target = find_list(board, str(arguments["list_name"]))
        if isinstance(target, str):
            return _result(self.name, target, error=True)
        card, source = found
        await self._trello.move_card(card.id, target.id)
        return _result(self.name, {"moved": card.name, "from": source.name, "to": target.name})


class CompleteTrelloCardTool(_TrelloTool):
    name = "trello_complete_card"
    description = (
        "Mark a Trello card's task as done (completes its due date). Use when the owner says "
        "a task is finished. The card is matched by id or by (part of) its name."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"card": {"type": "string", "description": "Card id or (part of) its name."}},
        "required": ["card"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        found = find_card(board, str(arguments["card"]))
        if isinstance(found, str):
            return _result(self.name, found, error=True)
        card, lst = found
        await self._trello.complete_card(card.id)
        return _result(self.name, {"completed": card.name, "list": lst.name})


class ArchiveTrelloCardTool(_TrelloTool):
    name = "trello_archive_card"
    description = (
        "Archive a Trello card (it can be restored from Trello's archive — cards are never "
        "deleted). Only when the owner explicitly asks to archive or remove a card."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"card": {"type": "string", "description": "Card id or (part of) its name."}},
        "required": ["card"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        found = find_card(board, str(arguments["card"]))
        if isinstance(found, str):
            return _result(self.name, found, error=True)
        card, lst = found
        await self._trello.archive_card(card.id)
        return _result(self.name, {"archived": card.name, "list": lst.name})


class CreateTrelloListTool(_TrelloTool):
    name = "trello_create_list"
    description = (
        "Create a new list (column) on the Trello board, e.g. for a new client or project. "
        "If a list with the same name already exists, it is returned instead of a duplicate."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"name": {"type": "string", "description": "The new list's name."}},
        "required": ["name"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        name = str(arguments["name"]).strip()
        if not name:
            return _result(self.name, "List name is empty.", error=True)
        existing = [lst for lst in board.lists if _norm(lst.name) == _norm(name)]
        if existing:
            return _result(self.name, {"already_exists": existing[0].name, "id": existing[0].id})
        created = await self._trello.create_list(name)
        if created is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        return _result(self.name, {"created_list": created.name, "id": created.id})


class AddTrelloTaskTool(_TrelloTool):
    name = "trello_add_task"
    description = (
        "Add a task to an EXISTING Trello card — e.g. a client's card — as a checklist item. "
        "Use this whenever the owner asks for a task for a client or project that already "
        "has a card, instead of creating a new card. The card is matched by id or by (part "
        "of) its name; if several cards match, ask the owner which one."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "card": {"type": "string", "description": "Card id or (part of) its name."},
            "task": {"type": "string", "description": "The task to add."},
        },
        "required": ["card", "task"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        task = str(arguments["task"]).strip()
        if not task:
            return _result(self.name, "Task is empty.", error=True)
        found = find_card(board, str(arguments["card"]))
        if isinstance(found, str):
            return _result(self.name, found, error=True)
        card, lst = found
        open_items = [
            item for checklist in card.checklists for item in checklist.items if not item.complete
        ]
        if any(_norm(item.name) == _norm(task) for item in open_items):
            return _result(self.name, {"already_exists": task, "card": card.name})
        if not await self._trello.add_checklist_item(card.id, task):
            return _result(self.name, _NOT_CONFIGURED, error=True)
        return _result(self.name, {"added": task, "card": card.name, "list": lst.name})


class CompleteTrelloTaskTool(_TrelloTool):
    name = "trello_complete_task"
    description = (
        "Mark one task (checklist item) on a Trello card as done — e.g. when the owner says "
        "he finished a specific task for a client. The task is matched by (part of) its "
        "text among the card's open checklist items. To finish a whole card, use "
        "trello_complete_card instead."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "card": {"type": "string", "description": "Card id or (part of) its name."},
            "task": {"type": "string", "description": "The task's text (or part of it)."},
        },
        "required": ["card", "task"],
    }

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._board()
        if board is None:
            return _result(self.name, _NOT_CONFIGURED, error=True)
        found = find_card(board, str(arguments["card"]))
        if isinstance(found, str):
            return _result(self.name, found, error=True)
        card, _lst = found
        open_items = [
            item for checklist in card.checklists for item in checklist.items if not item.complete
        ]
        wanted = _norm(str(arguments["task"]))
        matches = [item for item in open_items if _norm(item.name) == wanted] or [
            item for item in open_items if wanted and wanted in _norm(item.name)
        ]
        if len(matches) != 1:
            listed = "; ".join(item.name for item in (matches or open_items)) or "none"
            reason = "matches several" if matches else "matches no"
            return _result(
                self.name,
                f"'{arguments['task']}' {reason} open tasks on '{card.name}'. Open tasks: {listed}",
                error=True,
            )
        item = matches[0]
        if not await self._trello.complete_checklist_item(card.id, item.id):
            return _result(self.name, _NOT_CONFIGURED, error=True)
        return _result(self.name, {"completed_task": item.name, "card": card.name})
