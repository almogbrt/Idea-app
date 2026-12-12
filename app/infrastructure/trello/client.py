"""Thin wrapper around the Trello REST API.

One Trello account for the whole app (Almog's own board), configured via an
API key + token in `Settings`. Reads the board and cards; the only write is
marking a card complete when its My Day task is finished.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, cast

import httpx

from app.application.ports.trello_port import TrelloPort
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.domain.entities import (
    TrelloBoard,
    TrelloCard,
    TrelloChecklist,
    TrelloChecklistItem,
    TrelloList,
)

logger = get_logger(__name__)

_UNSET = frozenset({"", "unset"})
_TIMEOUT_SECONDS = 15.0
_CARD_FIELDS = "id,name,idList,pos,due,dueComplete,shortUrl,url,labels,dateLastActivity"
_MISSING_CREDENTIALS_RETRY_SECONDS = 300.0

CredentialsResolver = Callable[[], tuple[str, str] | None]
"""Blocking lookup of (api_key, token), e.g. from Secret Manager. Returns
`None` when they don't exist yet."""


def _parse_datetime(raw: Any) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_card(raw: dict[str, Any]) -> TrelloCard:
    checklists = [
        TrelloChecklist(
            name=str(checklist.get("name", "")),
            items=[
                TrelloChecklistItem(
                    name=str(item.get("name", "")),
                    complete=item.get("state") == "complete",
                )
                for item in sorted(checklist.get("checkItems", []), key=lambda i: i.get("pos", 0))
            ],
        )
        for checklist in sorted(raw.get("checklists", []), key=lambda c: c.get("pos", 0))
    ]
    return TrelloCard(
        id=str(raw["id"]),
        name=str(raw.get("name", "")),
        url=str(raw.get("shortUrl") or raw.get("url") or ""),
        due=_parse_datetime(raw.get("due")),
        due_complete=bool(raw.get("dueComplete")),
        labels=[str(label["name"]) for label in raw.get("labels", []) if label.get("name")],
        checklists=checklists,
        last_activity=_parse_datetime(raw.get("dateLastActivity")),
    )


def build_board(
    board: dict[str, Any], lists: list[dict[str, Any]], cards: list[dict[str, Any]]
) -> TrelloBoard:
    cards_by_list: dict[str, list[dict[str, Any]]] = {}
    for card in cards:
        cards_by_list.setdefault(str(card.get("idList")), []).append(card)

    ordered_lists = sorted(lists, key=lambda item: item.get("pos", 0))
    return TrelloBoard(
        id=str(board.get("id", "")),
        name=str(board.get("name", "")),
        url=str(board.get("url", "")),
        lists=[
            TrelloList(
                id=str(lst["id"]),
                name=str(lst.get("name", "")),
                cards=[
                    _parse_card(card)
                    for card in sorted(
                        cards_by_list.get(str(lst["id"]), []), key=lambda c: c.get("pos", 0)
                    )
                ],
            )
            for lst in ordered_lists
        ],
        fetched_at=datetime.now(UTC),
    )


class TrelloClient(TrelloPort):
    def __init__(
        self,
        api_key: str,
        token: str,
        board_id: str,
        base_url: str = "https://api.trello.com/1",
        credentials_resolver: CredentialsResolver | None = None,
    ) -> None:
        self._api_key = api_key.strip()
        self._token = token.strip()
        self._board_id = board_id.strip()
        self._base_url = base_url.rstrip("/")
        self._credentials_resolver = credentials_resolver
        self._next_resolve_at = 0.0

    @property
    def configured(self) -> bool:
        return not ({self._api_key, self._token, self._board_id} & _UNSET)

    async def _ensure_credentials(self) -> None:
        if self.configured or self._credentials_resolver is None or self._board_id in _UNSET:
            return
        if time.monotonic() < self._next_resolve_at:
            return
        resolved = await asyncio.to_thread(self._credentials_resolver)
        if resolved is None:
            self._next_resolve_at = time.monotonic() + _MISSING_CREDENTIALS_RETRY_SECONDS
            return
        self._api_key, self._token = (value.strip() for value in resolved)

    async def get_board(self) -> TrelloBoard | None:
        await self._ensure_credentials()
        if not self.configured:
            return None
        board_path = f"/boards/{self._board_id}"
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            board = await self._get(http, board_path, {"fields": "id,name,url"})
            lists = await self._get(
                http, f"{board_path}/lists", {"filter": "open", "fields": "id,name,pos"}
            )
            cards = await self._get(
                http,
                f"{board_path}/cards",
                {
                    "filter": "open",
                    "fields": _CARD_FIELDS,
                    "checklists": "all",
                    "checklist_fields": "name,pos",
                },
            )
        return build_board(
            cast(dict[str, Any], board),
            cast(list[dict[str, Any]], lists),
            cast(list[dict[str, Any]], cards),
        )

    async def get_card(self, card_id: str) -> TrelloCard | None:
        await self._ensure_credentials()
        if not self.configured:
            return None
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            try:
                raw = await self._get(
                    http,
                    f"/cards/{card_id}",
                    {"fields": _CARD_FIELDS, "checklists": "all", "checklist_fields": "name,pos"},
                )
            except ExternalServiceError as exc:
                if "(404)" in str(exc) or "(400)" in str(exc):
                    return None
                raise
        return _parse_card(cast(dict[str, Any], raw))

    async def complete_card(self, card_id: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "PUT", f"/cards/{card_id}", {"dueComplete": "true"})
        return True

    async def _get(self, http: httpx.AsyncClient, path: str, params: dict[str, str]) -> Any:
        return await self._request(http, "GET", path, params)

    async def _request(
        self, http: httpx.AsyncClient, method: str, path: str, params: dict[str, str]
    ) -> Any:
        try:
            response = await http.request(
                method, path, params={**params, "key": self._api_key, "token": self._token}
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(f"Trello request failed: {type(exc).__name__}") from exc
        if response.status_code >= 400:
            # Never log the URL — it carries the key and token as query params.
            logger.warning(
                "trello.request_failed", method=method, path=path, status=response.status_code
            )
            raise ExternalServiceError(f"Trello API error ({response.status_code})")
        return response.json()
