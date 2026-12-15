from __future__ import annotations

import json

from app.agents.trello.tools import AddTrelloTaskTool, CompleteTrelloTaskTool
from app.domain.entities import TrelloChecklist, TrelloChecklistItem
from tests.unit.agents.test_trello_tools import _board, _BoardTrello, _ctx


def _with_checklist() -> _BoardTrello:
    board = _board()
    alex = board.lists[0].cards[0]
    alex.checklists = [
        TrelloChecklist(
            name="משימות",
            items=[
                TrelloChecklistItem(name="לשלוח הצעת מחיר", complete=False, id="i1"),
                TrelloChecklistItem(name="לשלוח תפריט", complete=False, id="i2"),
                TrelloChecklistItem(name="פגישת פתיחה", complete=True, id="i3"),
            ],
        )
    ]
    return _BoardTrello(board)


async def test_add_task_to_existing_card_by_partial_name() -> None:
    trello = _BoardTrello(_board())
    result = await AddTrelloTaskTool(trello).execute(
        {"card": "אלכס", "task": " לבדוק קוסט "}, _ctx()
    )
    assert not result.is_error
    assert trello.checklist_items == [("c1", "לבדוק קוסט")]
    assert trello.created == []


async def test_add_task_skips_duplicate_open_item() -> None:
    trello = _with_checklist()
    result = await AddTrelloTaskTool(trello).execute(
        {"card": "אלכס", "task": "לשלוח הצעת מחיר"}, _ctx()
    )
    assert json.loads(result.content)["already_exists"] == "לשלוח הצעת מחיר"
    assert trello.checklist_items == []


async def test_add_task_ambiguous_card_asks() -> None:
    trello = _BoardTrello(_board())
    result = await AddTrelloTaskTool(trello).execute({"card": "-", "task": "x"}, _ctx())
    assert result.is_error
    assert "several cards" in result.content
    assert trello.checklist_items == []


async def test_complete_task_by_partial_text() -> None:
    trello = _with_checklist()
    result = await CompleteTrelloTaskTool(trello).execute(
        {"card": "אלכס", "task": "הצעת מחיר"}, _ctx()
    )
    assert not result.is_error
    assert trello.completed_items == [("c1", "i1")]


async def test_complete_task_ambiguous_lists_options() -> None:
    trello = _with_checklist()
    result = await CompleteTrelloTaskTool(trello).execute({"card": "אלכס", "task": "לשלוח"}, _ctx())
    assert result.is_error
    assert "several" in result.content and "לשלוח תפריט" in result.content
    assert trello.completed_items == []


async def test_complete_task_ignores_done_items() -> None:
    trello = _with_checklist()
    result = await CompleteTrelloTaskTool(trello).execute(
        {"card": "אלכס", "task": "פגישת פתיחה"}, _ctx()
    )
    assert result.is_error
    assert trello.completed_items == []
