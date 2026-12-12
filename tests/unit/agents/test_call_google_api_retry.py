from __future__ import annotations

from typing import Any

import pytest
from googleapiclient.errors import HttpError

from app.agents import _shared
from app.agents._shared import call_google_api
from app.core.exceptions import ExternalServiceError


class _Resp(dict[str, Any]):
    def __init__(self, status: int) -> None:
        super().__init__(status=str(status))
        self.status = status
        self.reason = "quota"


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    async def instant(_: float) -> None:
        return None

    monkeypatch.setattr(_shared.asyncio, "sleep", instant)


async def test_retries_rate_limit_then_succeeds() -> None:
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        if calls["n"] == 1:
            raise HttpError(_Resp(429), b"{}")  # type: ignore[arg-type]
        return "ok"

    assert await call_google_api(fn, action="t", retries=2) == "ok"
    assert calls["n"] == 2


async def test_network_error_becomes_external_service_error() -> None:
    def fn() -> str:
        raise TimeoutError

    with pytest.raises(ExternalServiceError, match="Network error"):
        await call_google_api(fn, action="t", retries=1)


async def test_no_retry_by_default() -> None:
    calls = {"n": 0}

    def fn() -> str:
        calls["n"] += 1
        raise HttpError(_Resp(503), b"{}")  # type: ignore[arg-type]

    with pytest.raises(ExternalServiceError):
        await call_google_api(fn, action="t")
    assert calls["n"] == 1
