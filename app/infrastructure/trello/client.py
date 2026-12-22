"""Thin wrapper around the Trello REST API.

One Trello account for the whole app (Almog's own board), configured via an
API key + token in `Settings`. Reads the board and cards; writes are limited
to creating lists and creating, moving, completing and archiving cards
(never deleting).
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
# After Trello rejects the credentials (401), re-read them from Secret
# Manager at most this often, so a fixed secret is picked up without a restart.
_REJECTED_CREDENTIALS_RETRY_SECONDS = 60.0
_HEX = frozenset("0123456789abcdef")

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
                    id=str(item.get("id", "")),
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
        self._credentials_rejected = False

    @property
    def configured(self) -> bool:
        return not ({self._api_key, self._token, self._board_id} & _UNSET)

    async def _ensure_credentials(self) -> None:
        if self._credentials_resolver is None or self._board_id in _UNSET:
            return
        if self.configured and not self._credentials_rejected:
            return
        if time.monotonic() < self._next_resolve_at:
            return
        resolved = await asyncio.to_thread(self._credentials_resolver)
        if resolved is None:
            self._next_resolve_at = time.monotonic() + _MISSING_CREDENTIALS_RETRY_SECONDS
            return
        self._api_key, self._token = (value.strip() for value in resolved)
        self._credentials_rejected = False

    def _credential_shape(self) -> dict[str, Any]:
        """What the loaded key/token look like — never the values themselves."""
        key, token = self._api_key, self._token
        return {
            "key_length": len(key),
            "key_is_hex": bool(key) and set(key.lower()) <= _HEX,
            "token_length": len(token),
            "token_starts_with_atta": token.startswith("ATTA"),
            "has_suspicious_chars": any(
                not c.isascii() or c.isspace() or c in "\"'<>" for c in key + token
            ),
        }

    async def diagnose(self) -> dict[str, Any]:
        """Connection check for the dashboard: credential shape plus the
        HTTP status Trello returns for the account and for the board."""
        await self._ensure_credentials()
        result: dict[str, Any] = {"configured": self.configured, **self._credential_shape()}
        if not self.configured:
            return result
        auth = {"key": self._api_key, "token": self._token, "fields": "id"}
        checks = {"member": "/members/me", "board": f"/boards/{self._board_id}"}
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            for name, path in checks.items():
                try:
                    response = await http.get(path, params=auth)
                except httpx.HTTPError as exc:
                    result[f"{name}_status"] = type(exc).__name__
                    continue
                result[f"{name}_status"] = response.status_code
                if response.status_code >= 400:
                    result[f"{name}_message"] = response.text[:120]
        return result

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

    async def create_card(
        self, list_id: str, name: str, description: str = "", due: str | None = None
    ) -> TrelloCard | None:
        await self._ensure_credentials()
        if not self.configured:
            return None
        params = {"idList": list_id, "name": name, "pos": "bottom", "fields": _CARD_FIELDS}
        if description:
            params["desc"] = description
        if due:
            params["due"] = due
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            raw = await self._request(http, "POST", "/cards", params)
        return _parse_card(cast(dict[str, Any], raw))

    async def create_list(self, name: str) -> TrelloList | None:
        await self._ensure_credentials()
        if not self.configured:
            return None
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            raw = await self._request(
                http, "POST", f"/boards/{self._board_id}/lists", {"name": name, "pos": "bottom"}
            )
        data = cast(dict[str, Any], raw)
        return TrelloList(id=str(data["id"]), name=str(data.get("name", name)), cards=[])

    async def add_checklist_item(self, card_id: str, name: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            checklists = cast(
                list[dict[str, Any]],
                await self._get(http, f"/cards/{card_id}/checklists", {"fields": "id,pos"}),
            )
            if checklists:
                checklist_id = str(min(checklists, key=lambda c: c.get("pos", 0))["id"])
            else:
                created = await self._request(
                    http, "POST", f"/cards/{card_id}/checklists", {"name": "משימות"}
                )
                checklist_id = str(cast(dict[str, Any], created)["id"])
            await self._request(
                http,
                "POST",
                f"/checklists/{checklist_id}/checkItems",
                {"name": name, "pos": "bottom"},
            )
        return True

    async def complete_checklist_item(self, card_id: str, item_id: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(
                http, "PUT", f"/cards/{card_id}/checkItem/{item_id}", {"state": "complete"}
            )
        return True

    async def update_card(
        self, card_id: str, *, name: str | None = None, due: datetime | None = None,
        clear_due: bool = False, complete: bool | None = None,
    ) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        changes: dict[str, str] = {}
        if name is not None:
            changes["name"] = name
        if clear_due:
            changes["due"] = ""
        elif due is not None:
            changes["due"] = due.isoformat()
        if complete is not None:
            changes["dueComplete"] = "true" if complete else "false"
        if not changes:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "PUT", f"/cards/{card_id}", changes)
        return True

    async def update_checklist_item(
        self, card_id: str, item_id: str, *, name: str | None = None,
        complete: bool | None = None,
    ) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        changes: dict[str, str] = {}
        if name is not None:
            changes["name"] = name
        if complete is not None:
            changes["state"] = "complete" if complete else "incomplete"
        if not changes:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "PUT", f"/cards/{card_id}/checkItem/{item_id}", changes)
        return True

    async def move_card(self, card_id: str, list_id: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "PUT", f"/cards/{card_id}", {"idList": list_id})
        return True

    async def archive_card(self, card_id: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "PUT", f"/cards/{card_id}", {"closed": "true"})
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
        if response.status_code == 401 and self._credentials_resolver is not None:
            # Maybe the secret was fixed since we read it: re-read soon.
            self._credentials_rejected = True
            self._next_resolve_at = time.monotonic() + _REJECTED_CREDENTIALS_RETRY_SECONDS
        if response.status_code >= 400:
            # Never log the URL — it carries the key and token as query params.
            logger.warning(
                "trello.request_failed", method=method, path=path, status=response.status_code
            )
            raise ExternalServiceError(f"Trello API error ({response.status_code})")
        return response.json()
    async def delete_card(self, card_id: str) -> bool:
        await self._ensure_credentials()
        if not self.configured:
            return False
        async with httpx.AsyncClient(base_url=self._base_url, timeout=_TIMEOUT_SECONDS) as http:
            await self._request(http, "DELETE", f"/cards/{card_id}", {})
            return True

    
