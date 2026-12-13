from __future__ import annotations

from typing import Any

import httpx
import pytest

from app.core.exceptions import ExternalServiceError
from app.infrastructure.trello.client import TrelloClient, build_board

_BOARD = {"id": "b1", "name": "הלוח שלי", "url": "https://trello.com/b/x"}
_LISTS = [
    {"id": "l2", "name": "ממתין", "pos": 2},
    {"id": "l1", "name": "לידים לטיפול ומעקב", "pos": 1},
]
_CARDS: list[dict[str, Any]] = [
    {
        "id": "c2",
        "name": "שני",
        "idList": "l1",
        "pos": 2,
        "due": None,
        "dueComplete": False,
        "shortUrl": "https://trello.com/c/2",
        "labels": [],
        "dateLastActivity": "2026-12-10T08:00:00.000Z",
        "checklists": [],
    },
    {
        "id": "c1",
        "name": "BARON'S",
        "idList": "l1",
        "pos": 1,
        "due": "2026-12-20T07:00:00.000Z",
        "dueComplete": False,
        "shortUrl": "https://trello.com/c/1",
        "labels": [{"name": "לקוח"}, {"name": ""}],
        "dateLastActivity": None,
        "checklists": [
            {
                "name": "תהליך קליטת לקוח חדש",
                "pos": 1,
                "checkItems": [
                    {"name": "הדרכה לעובדים", "state": "incomplete", "pos": 2},
                    {"name": "תפריט", "state": "complete", "pos": 1},
                ],
            }
        ],
    },
]


def test_build_board_orders_lists_and_cards_and_parses_checklists() -> None:
    board = build_board(_BOARD, _LISTS, _CARDS)

    assert [lst.name for lst in board.lists] == ["לידים לטיפול ומעקב", "ממתין"]
    leads = board.lists[0]
    assert [c.name for c in leads.cards] == ["BARON'S", "שני"]
    card = leads.cards[0]
    assert card.labels == ["לקוח"]
    assert card.due is not None and card.due.day == 20
    items = card.checklists[0].items
    assert [(i.name, i.complete) for i in items] == [("תפריט", True), ("הדרכה לעובדים", False)]
    assert board.lists[1].cards == []


async def test_not_configured_returns_none() -> None:
    client = TrelloClient(api_key="unset", token="", board_id="b1")
    assert await client.get_board() is None


async def test_resolver_supplies_credentials_and_missing_is_cached() -> None:
    calls = 0

    def resolver() -> tuple[str, str] | None:
        nonlocal calls
        calls += 1
        return None

    client = TrelloClient(api_key="", token="", board_id="b1", credentials_resolver=resolver)
    assert await client.get_board() is None
    assert await client.get_board() is None
    assert calls == 1  # negative result is cached, not re-fetched every request


async def test_fetches_board_with_key_and_token(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        path = request.url.path
        if path.endswith("/lists"):
            return httpx.Response(200, json=_LISTS)
        if path.endswith("/cards"):
            return httpx.Response(200, json=_CARDS)
        return httpx.Response(200, json=_BOARD)

    transport = httpx.MockTransport(handler)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs)
    )

    client = TrelloClient(
        api_key="", token="", board_id="b1", credentials_resolver=lambda: ("k", "t")
    )
    board = await client.get_board()

    assert board is not None and board.name == "הלוח שלי"
    assert all(r.url.params["key"] == "k" and r.url.params["token"] == "t" for r in seen)


async def test_http_error_raises_external_service_error(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(401, text="invalid token"))
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs)
    )
    client = TrelloClient(api_key="k", token="t", board_id="b1")

    with pytest.raises(ExternalServiceError):
        await client.get_board()


def _mock_trello(monkeypatch: pytest.MonkeyPatch, handler: Any) -> None:
    transport = httpx.MockTransport(handler)
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: real_client(transport=transport, **kwargs)
    )


async def test_rejected_credentials_are_reread_from_secret_manager(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.infrastructure.trello import client as module

    secrets = iter([("old-key", "old-token"), ("new-key", "new-token")])

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.params["token"] == "old-token":
            return httpx.Response(401, text="invalid token")
        path = request.url.path
        if path.endswith("/lists"):
            return httpx.Response(200, json=_LISTS)
        if path.endswith("/cards"):
            return httpx.Response(200, json=_CARDS)
        return httpx.Response(200, json=_BOARD)

    _mock_trello(monkeypatch, handler)
    monkeypatch.setattr(module, "_REJECTED_CREDENTIALS_RETRY_SECONDS", 0.0)
    client = TrelloClient(
        api_key="", token="", board_id="b1", credentials_resolver=lambda: next(secrets)
    )

    with pytest.raises(ExternalServiceError):
        await client.get_board()
    board = await client.get_board()  # secret was fixed: re-read, no restart

    assert board is not None and board.name == "הלוח שלי"


async def test_diagnose_reports_shape_and_status_without_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, text="invalid token")

    _mock_trello(monkeypatch, handler)
    key, token = "0123456789abcdef0123456789abcdef", "ATTA" + "x" * 72
    client = TrelloClient(api_key=key, token=token, board_id="b1")

    result = await client.diagnose()

    assert result["configured"] is True
    assert result["key_length"] == 32 and result["key_is_hex"] is True
    assert result["token_length"] == 76 and result["token_starts_with_atta"] is True
    assert result["has_suspicious_chars"] is False
    assert result["member_status"] == 401 and result["board_status"] == 401
    assert key not in str(result) and token not in str(result)
