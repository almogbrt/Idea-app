"""Shared helpers for agent tools that call blocking `googleapiclient` code."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TypeVar

import httplib2  # type: ignore[import-untyped]
from google.auth.exceptions import TransportError
from googleapiclient.errors import HttpError

from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


_RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
_TRANSPORT_ERRORS = (TimeoutError, OSError, httplib2.HttpLib2Error, TransportError)


async def call_google_api(fn: Callable[[], T], *, action: str, retries: int = 0) -> T:
    """Runs a blocking googleapiclient `.execute()` call off the event loop,
    translating `HttpError` and network failures into our `ExternalServiceError`.

    `retries` re-runs the call on rate limits (429), Google 5xx and network
    errors with a short backoff. Only pass it for idempotent reads: retrying a
    write (e.g. sending an email) could duplicate it."""
    attempt = 0
    while True:
        try:
            return await asyncio.to_thread(fn)
        except HttpError as exc:
            if exc.status_code in _RETRYABLE_STATUSES and attempt < retries:
                attempt += 1
                logger.warning("google_api_retry", action=action, status=exc.status_code)
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            logger.error("google_api_error", action=action, status=exc.status_code, error=str(exc))
            raise ExternalServiceError(f"Google API error during '{action}': {exc.reason}") from exc
        except _TRANSPORT_ERRORS as exc:
            if attempt < retries:
                attempt += 1
                logger.warning("google_api_retry", action=action, error=type(exc).__name__)
                await asyncio.sleep(0.5 * 2**attempt)
                continue
            logger.error("google_api_network_error", action=action, error=repr(exc))
            raise ExternalServiceError(
                f"Network error reaching Google during '{action}': {type(exc).__name__}"
            ) from exc
