from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from app.agents.trello.tools import (
    ArchiveTrelloCardTool,
    CompleteTrelloCardTool,
    CreateTrelloCardTool,
    CreateTrelloListTool,
    GetTrelloBoardTool,
    MoveTrelloCardTool,
)
from app.application.ports.agent_tool import ToolExecutionContext
from app.domain.entities import TrelloBoard, TrelloCard, TrelloList
from tests.conftest import FakeTrelloPort, make_trello_card


class _BoardTrello(FakeTrelloPort):
    def __init__(self, board: TrelloBoard | None) -> None:
        super().__init__()
        self.board = board
        self.created: list[tuple[str, str, str, str | None]] = []
        self.moved: list[tuple[str, str]] = []
        self.archived: list[str] = []

    async def get_board(self) -> TrelloBoard | None:
        return self.board

    async def create_card(
        self, list_id: str, name: str, description: str = "", due: str | None = None
    ) -> TrelloCard | None:
        self.created.append((list_id, name, description, due))
        return make_trello_card("newcard", name)

    async def move_card(self, card_id: str, list_id: str) -> bool:
        self.moved.append((card_id, list_id))
        return True

    async def archive_card(self, card_id: str) -> bool:
        self.archived.append(card_id)
        return True


def _board() -> TrelloBoard:
    return TrelloBoard(
        id="b",
        name="הלוח שלי",
        url="https://trello.com/b/x",
        lists=[
            TrelloList(
                id="l1",
                name="לקוחות פעילים",
                cards=[
                    make_trello_card("c1", "אלכס – 20 טעמים חולון"),
                    make_trello_card("c2", "עבד - פיצה פיקס טייבה"),
                ],
            ),
            TrelloList(id="l2", name="משימות IDEA", cards=[make_trello_card("c3", "פוסט שבועי")]),
            TrelloList(id="l3", name="בהשהייה", cards=[]),
        ],
        fetched_at=datetime.now(UTC),
    )


def _ctx() -> ToolExecutionContext:
    return ToolExecutionContext(
        user_id=uuid.uuid4(), conversation_id=uuid.uuid4(), correlation_id="t"
    )


async def test_get_board_filters_by_query() -> None:
    result = await GetTrelloBoardTool(_BoardTrello(_board())).execute({"query": "אלכס"}, _ctx())
    data = json.loads(result.content)
    assert [lst["name"] for lst in data["lists"]] == ["לקוחות פעילים"]
    assert [c["name"] for c in data["lists"][0]["cards"]] == ["אלכס – 20 טעמים חולון"]


async def test_get_board_query_matching_list_returns_all_its_cards() -> None:
    result = await GetTrelloBoardTool(_BoardTrello(_board())).execute({"query": "משימות"}, _ctx())
    data = json.loads(result.content)
    assert data["lists"][0]["cards"][0]["name"] == "פוסט שבועי"


async def test_not_configured_is_an_error() -> None:
    result = await GetTrelloBoardTool(_BoardTrello(None)).execute({}, _ctx())
    assert result.is_error


async def test_create_card_resolves_list_by_partial_name() -> None:
    trello = _BoardTrello(_board())
    result = await CreateTrelloCardTool(trello).execute(
        {"list_name": "משימות", "name": "  לשלוח הצעת מחיר  "}, _ctx()
    )
    assert not result.is_error
    assert trello.created == [("l2", "לשלוח הצעת מחיר", "", None)]


async def test_create_card_unknown_list_lists_the_options() -> None:
    trello = _BoardTrello(_board())
    result = await CreateTrelloCardTool(trello).execute({"list_name": "xyz", "name": "a"}, _ctx())
    assert result.is_error and "בהשהייה" in result.content
    assert trello.created == []


async def test_move_card_by_name_fragment() -> None:
    trello = _BoardTrello(_board())
    result = await MoveTrelloCardTool(trello).execute(
        {"card": "פיצה פיקס", "list_name": "בהשהייה"}, _ctx()
    )
    assert not result.is_error
    assert trello.moved == [("c2", "l3")]


async def test_ambiguous_card_is_not_touched() -> None:
    trello = _BoardTrello(_board())
    result = await ArchiveTrelloCardTool(trello).execute({"card": "-"}, _ctx())
    assert result.is_error and "several" in result.content
    assert trello.archived == []


async def test_complete_and_archive_by_id() -> None:
    trello = _BoardTrello(_board())
    await CompleteTrelloCardTool(trello).execute({"card": "c3"}, _ctx())
    await ArchiveTrelloCardTool(trello).execute({"card": "c1"}, _ctx())
    assert trello.completed == ["c3"]
    assert trello.archived == ["c1"]


async def test_create_list_new_and_existing() -> None:
    trello = _BoardTrello(_board())
    created = json.loads(
        (await CreateTrelloListTool(trello).execute({"name": " לקוח חדש "}, _ctx())).content
    )
    assert created["created_list"] == "לקוח חדש"
    existing = json.loads(
        (await CreateTrelloListTool(trello).execute({"name": "בהשהייה"}, _ctx())).content
    )
    assert existing == {"already_exists": "בהשהייה", "id": "l3"}
