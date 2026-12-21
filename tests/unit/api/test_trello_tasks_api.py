from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.domain.entities import User
from app.interfaces.api.dependencies import get_container, get_current_user
from tests.conftest import FakeTrelloPort

_USER = User(
    id=uuid.uuid4(),
    google_sub="sub-trello",
    email="owner@example.com",
    name="Owner",
    created_at=datetime.now(UTC),
)
CARD = "a" * 24
LIST = "b" * 24


def _install(client: TestClient) -> FakeTrelloPort:
    trello = FakeTrelloPort()
    app = client.app
    app.dependency_overrides[get_current_user] = lambda: _USER  # type: ignore[attr-defined]
    app.dependency_overrides[get_container] = lambda: SimpleNamespace(  # type: ignore[attr-defined]
        trello_client=trello
    )
    return trello


def test_task_on_linked_card_is_a_checklist_item(client: TestClient) -> None:
    trello = _install(client)
    response = client.post(
        "/api/v1/trello/tasks", json={"ref": f"card:{CARD}", "name": " לשלוח תפריט "}
    )
    assert response.status_code == 201
    assert trello.checklist_items == [(CARD, "לשלוח תפריט")]


def test_task_on_linked_list_is_a_new_card(client: TestClient) -> None:
    trello = _install(client)
    response = client.post("/api/v1/trello/tasks", json={"ref": f"list:{LIST}", "name": "x"})
    assert response.status_code == 201
    assert trello.created_cards == [(LIST, "x")]


def test_bad_ref_is_rejected(client: TestClient) -> None:
    _install(client)
    response = client.post("/api/v1/trello/tasks", json={"ref": "card:nope", "name": "x"})
    assert response.status_code == 422


def test_card_update_checks_board_and_activity(client: TestClient) -> None:
    from unittest.mock import AsyncMock

    from app.domain.entities import TrelloBoard, TrelloList
    from tests.conftest import make_trello_card

    trello = _install(client)
    card = make_trello_card(CARD)
    trello.cards[CARD] = card
    board = TrelloBoard(
        id="board", name="Board", url="https://trello.com/b/board",
        lists=[TrelloList(id=LIST, name="Tasks", cards=[card])], fetched_at=datetime.now(UTC),
    )
    trello.get_board = AsyncMock(return_value=board)  # type: ignore[method-assign]
    trello.update_card = AsyncMock(return_value=True)  # type: ignore[method-assign]
    result = client.patch(
        f"/api/v1/trello/cards/{CARD}",
        json={"name": "updated", "expected_last_activity": None},
    )
    assert result.status_code == 200
    trello.update_card.assert_awaited_once()
    trello.update_card.reset_mock()
    result = client.patch(
        f"/api/v1/trello/cards/{CARD}",
        json={"name": "overwrite", "expected_last_activity": "2026-12-21T00:00:00Z"},
    )
    assert result.status_code == 409
    trello.update_card.assert_not_awaited()
    result = client.patch(
        f"/api/v1/trello/cards/{'c' * 24}",
        json={"name": "outside", "expected_last_activity": None},
    )
    assert result.status_code == 404
    trello.update_card.assert_not_awaited()
    result = client.patch(
        f"/api/v1/trello/cards/{CARD}",
        json={"name": "   ", "expected_last_activity": None},
    )
    assert result.status_code == 422
    trello.update_card.assert_not_awaited()


def test_item_update_rejects_wrong_parent(client: TestClient) -> None:
    from unittest.mock import AsyncMock

    from app.domain.entities import TrelloBoard, TrelloList
    from tests.conftest import make_trello_card

    trello = _install(client)
    card = make_trello_card(CARD)
    trello.cards[CARD] = card
    board = TrelloBoard(
        id="board", name="Board", url="https://trello.com/b/board",
        lists=[TrelloList(id=LIST, name="Tasks", cards=[card])], fetched_at=datetime.now(UTC),
    )
    trello.get_board = AsyncMock(return_value=board)  # type: ignore[method-assign]
    trello.update_checklist_item = AsyncMock(return_value=True)  # type: ignore[method-assign]
    result = client.patch(
        f"/api/v1/trello/cards/{CARD}/items/{'d' * 24}",
        json={"complete": True, "expected_last_activity": None},
    )
    assert result.status_code == 404
    trello.update_checklist_item.assert_not_awaited()
