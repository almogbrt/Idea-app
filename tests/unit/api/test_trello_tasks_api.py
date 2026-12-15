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
