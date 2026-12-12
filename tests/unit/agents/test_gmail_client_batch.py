from __future__ import annotations

import uuid
from typing import Any

from app.agents.gmail.client import GmailClient


class _Req:
    def __init__(self, result: Any) -> None:
        self.result = result

    def execute(self) -> Any:
        return self.result


class _Batch:
    def __init__(self, callback: Any, store: dict[str, Any]) -> None:
        self.callback = callback
        self.store = store
        self.items: list[tuple[str, Any]] = []

    def add(self, request: Any, request_id: str) -> None:
        self.items.append((request_id, request))

    def execute(self) -> None:
        self.store["batch_size"] = len(self.items)
        for request_id, request in self.items:
            if request.result is None:
                self.callback(request_id, None, RuntimeError("boom"))
            else:
                self.callback(request_id, request.result, None)


class _Messages:
    def __init__(self, ids: list[str], failing: set[str]) -> None:
        self.ids = ids
        self.failing = failing

    def list(self, **_: Any) -> _Req:
        return _Req({"messages": [{"id": i} for i in self.ids]})

    def get(self, *, id: str, **_: Any) -> _Req:  # noqa: A002 - mirrors the Gmail API
        if id in self.failing:
            return _Req(None)
        return _Req(
            {
                "id": id,
                "snippet": f"snippet {id}",
                "payload": {"headers": [{"name": "From", "value": f"{id}@x"}]},
            }
        )


class _Service:
    def __init__(self, ids: list[str], failing: set[str]) -> None:
        self._messages = _Messages(ids, failing)
        self.store: dict[str, Any] = {}

    def users(self) -> _Service:
        return self

    def messages(self) -> _Messages:
        return self._messages

    def new_batch_http_request(self, callback: Any) -> _Batch:
        return _Batch(callback, self.store)


class _Factory:
    def __init__(self, service: _Service) -> None:
        self.service = service

    async def gmail(self, user_id: uuid.UUID) -> _Service:
        return self.service


async def test_fetches_metadata_in_one_batch_keeps_order_and_skips_failures() -> None:
    service = _Service(["m1", "m2", "m3"], failing={"m2"})
    client = GmailClient(_Factory(service))  # type: ignore[arg-type]

    summaries = await client.list_messages(uuid.uuid4(), query=None, max_results=3)

    assert service.store["batch_size"] == 3
    assert [s["id"] for s in summaries] == ["m1", "m3"]
    assert summaries[0]["from"] == "m1@x"
    assert summaries[0]["subject"] == ""


async def test_empty_inbox_makes_no_batch_call() -> None:
    service = _Service([], failing=set())
    client = GmailClient(_Factory(service))  # type: ignore[arg-type]

    assert await client.list_messages(uuid.uuid4(), query=None, max_results=5) == []
    assert "batch_size" not in service.store
