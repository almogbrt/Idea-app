"""Reads the monthly projection from Almog's annual cash-flow plan sheet
(e.g. "תזרים IDEA 2027").

Unlike `cash_flow_adapter` (which needs a hand-made `IDEA_OS` tab), this reads
the plan's own `תזרים חודשי` tab directly. It is still layout-tolerant: rows
are matched by their label in column A, and month columns by an `MM/YYYY`
header, so adding/moving rows or columns, or a yearly total column, doesn't
break it. The `תמונת מצב` summary tab is passed through as label/value text.
"""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import re
import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Any, TypeVar

from app.agents.google_sheets.client import SheetsClient
from app.agents.google_sheets.daily_cash_flow import (
    DAILY_RANGE,
    INCOME_RANGE,
    build_daily_cash_flow,
)
from app.application.ports.cash_flow_forecast_port import CashFlowForecastPort
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.domain.entities import (
    CashFlowForecast,
    CashFlowForecastMonth,
    CashFlowHighlight,
    DailyCashFlow,
)

logger = get_logger(__name__)

_T = TypeVar("_T", CashFlowForecast, DailyCashFlow)

_DEFAULT_MONTHLY_TAB = "תזרים חודשי - משיכה משתנה"
_SUMMARY_RANGE = "'תמונת מצב'!A1:B40"
_DEFAULT_TITLE = "תחזית תזרים"

# The dashboard asks for the forecast several times at once (top panel,
# finance section, focus/visibility refreshes, a minute poll). Reads within
# this window share one Sheets fetch, so sheet edits still show within ~20s.
_FRESH_SECONDS = 20.0
# If Google can't be reached (quota, network blip), keep serving the last good
# read, flagged as stale, rather than wiping the numbers off the screen.
_STALE_MAX_SECONDS = 6 * 60 * 60.0
# Upper bound for one load (several Sheets calls with retries). Past it the
# request fails fast (or serves the last good read) instead of holding the
# per-user lock — and every request queued behind it — hostage.
_LOAD_TIMEOUT_SECONDS = 45.0

_MONTH_HEADER = re.compile(r"^\s*(\d{1,2})/(\d{4})\s*$")

# (normalized label prefix, field). Order matters only for readability —
# each field takes the first row whose label starts with its prefix.
_ROW_FIELDS = (
    ("יתרת פתיחה", "opening_balance"),
    ('סה"כ תקבולים', "total_receipts"),
    ('סה"כ תשלומים', "total_payments"),
    ("תזרים נטו", "net_flow"),
    ('יתרת עו"ש צפויה', "projected_balance"),
    ("הכנסה לאיזון", "breakeven_income"),
    ("מרווח מהמסגרת", "credit_margin"),
    ('סה"כ גבייה', "collections"),
    ("משיכת בעלים לפי שכר", "owner_draw"),
    ("יתרה לאחר משיכה", "balance_after_draw"),
)


def _normalize_label(raw: Any) -> str:
    text = str(raw).replace("״", '"').replace("”", '"').replace("“", '"')
    return " ".join(text.split())


def _to_float(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    negative = text.startswith("(") and text.endswith(")")
    cleaned = re.sub(r"[₪,\s()]", "", text)
    with contextlib.suppress(ValueError):
        value = float(cleaned)
        return -value if negative else value
    return None


def _cell(row: list[Any], index: int) -> Any:
    return row[index] if index < len(row) else ""


class GoogleSheetsCashFlowForecastAdapter(CashFlowForecastPort):
    def __init__(
        self,
        client: SheetsClient,
        spreadsheet_id: str,
        title: str = "",
        monthly_tab: str = _DEFAULT_MONTHLY_TAB,
    ) -> None:
        self._client = client
        self._spreadsheet_id = spreadsheet_id
        self._title = title or _DEFAULT_TITLE
        self._monthly_range = f"'{monthly_tab or _DEFAULT_MONTHLY_TAB}'!A1:Z150"
        # Singleton adapter: per-user cache of the last good read, and a lock
        # so concurrent requests wait for one fetch instead of each hitting Sheets.
        self._cache: dict[tuple[uuid.UUID, str], tuple[Any, float]] = {}
        self._locks: dict[tuple[uuid.UUID, str], asyncio.Lock] = {}

    async def get_forecast(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        if not self._spreadsheet_id:
            return None
        return await self._cached((user_id, "monthly"), lambda: self._fetch(user_id))

    async def get_daily(
        self, user_id: uuid.UUID, today: date, horizon_days: int = 14
    ) -> DailyCashFlow | None:
        if not self._spreadsheet_id:
            return None
        key = (user_id, f"daily:{today.isoformat()}:{horizon_days}")
        return await self._cached(key, lambda: self._fetch_daily(user_id, today, horizon_days))

    async def _cached(
        self,
        key: tuple[uuid.UUID, str],
        load: Callable[[], Awaitable[_T | None]],
    ) -> _T | None:
        async with self._locks.setdefault(key, asyncio.Lock()):
            cached = self._cache.get(key)
            now = time.monotonic()
            if cached is not None and now - cached[1] < _FRESH_SECONDS:
                return cached[0]  # type: ignore[no-any-return]
            try:
                try:
                    value = await asyncio.wait_for(load(), timeout=_LOAD_TIMEOUT_SECONDS)
                except TimeoutError as exc:
                    logger.error("cash_flow_forecast.load_timeout", kind=key[1])
                    raise ExternalServiceError(
                        "Google Sheets לא ענה בזמן. ננסה שוב בעוד דקה."
                    ) from exc
            except ExternalServiceError:
                if cached is not None and cached[0] is not None and (
                    now - cached[1] < _STALE_MAX_SECONDS
                ):
                    logger.warning("cash_flow_forecast.serving_stale", kind=key[1])
                    return dataclasses.replace(cached[0], stale=True)  # type: ignore[no-any-return]
                raise
            self._cache[key] = (value, time.monotonic())
            return value

    async def _fetch_daily(
        self, user_id: uuid.UUID, today: date, horizon_days: int
    ) -> DailyCashFlow | None:
        try:
            daily, income, monthly = await self._client.read_ranges(
                user_id,
                self._spreadsheet_id,
                [DAILY_RANGE, INCOME_RANGE, self._monthly_range],
                value_render_option="FORMATTED_VALUE",
            )
        except ExternalServiceError:
            # One of the tabs is missing (that fails the whole batch): the
            # daily tab is required, the other two are optional.
            daily = await self._client.read_range(user_id, self._spreadsheet_id, DAILY_RANGE)
            income, monthly = [], []
        return build_daily_cash_flow(
            daily,
            income,
            today=today,
            horizon_days=horizon_days,
            fetched_at=datetime.now(UTC),
            sheet_url=f"https://docs.google.com/spreadsheets/d/{self._spreadsheet_id}/edit",
            monthly_rows=monthly,
        )

    async def _fetch(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        # Formatted pass for the month headers (they may be real dates in the
        # sheet, which UNFORMATTED_VALUE would turn into serial numbers) and the
        # summary tab; unformatted pass for exact numeric values. 2 requests.
        formatted, summary = await self._read_formatted(user_id)
        raw = await self._client.read_range(
            user_id,
            self._spreadsheet_id,
            self._monthly_range,
            value_render_option="UNFORMATTED_VALUE",
        )

        month_columns = self._find_month_columns(formatted)
        if not month_columns:
            return None

        field_rows = self._find_field_rows(formatted)
        if "projected_balance" not in field_rows:
            return None

        months: list[CashFlowForecastMonth] = []
        for column, month_label in month_columns:
            values: dict[str, float | None] = {}
            for _, field in _ROW_FIELDS:
                row_index = field_rows.get(field)
                if row_index is None or row_index >= len(raw):
                    values[field] = None
                    continue
                values[field] = _to_float(_cell(raw[row_index], column))
            # On the variable-withdrawal tab the month really ends after the
            # owner draw: that's the balance that carries into next month.
            after_draw = values.pop("balance_after_draw")
            if after_draw is not None:
                values["projected_balance"] = after_draw
            months.append(CashFlowForecastMonth(month=month_label, **values))

        return CashFlowForecast(
            title=self._title,
            months=months,
            highlights=self._parse_highlights(summary),
            fetched_at=datetime.now(UTC),
            sheet_url=f"https://docs.google.com/spreadsheets/d/{self._spreadsheet_id}/edit",
        )

    @staticmethod
    def _find_month_columns(rows: list[list[Any]]) -> list[tuple[int, str]]:
        for row in rows:
            columns: list[tuple[int, str]] = []
            for index, cell in enumerate(row):
                match = _MONTH_HEADER.match(str(cell))
                if match:
                    columns.append((index, f"{int(match.group(1)):02d}/{match.group(2)}"))
            if len(columns) >= 2:
                return columns
        return []

    @staticmethod
    def _find_field_rows(rows: list[list[Any]]) -> dict[str, int]:
        found: dict[str, int] = {}
        for index, row in enumerate(rows):
            if not row:
                continue
            label = _normalize_label(row[0])
            for prefix, field in _ROW_FIELDS:
                if field not in found and label.startswith(prefix):
                    found[field] = index
        return found

    async def _read_formatted(self, user_id: uuid.UUID) -> tuple[list[list[Any]], list[list[Any]]]:
        """Monthly tab + summary tab in one request. The summary is
        best-effort: if that tab is missing or renamed (which fails the batch),
        fall back to the monthly tab alone."""
        try:
            monthly, summary = await self._client.read_ranges(
                user_id,
                self._spreadsheet_id,
                [self._monthly_range, _SUMMARY_RANGE],
                value_render_option="FORMATTED_VALUE",
            )
            return monthly, summary
        except ExternalServiceError:
            logger.warning("cash_flow_forecast.summary_tab_unreadable")
            monthly = await self._client.read_range(
                user_id,
                self._spreadsheet_id,
                self._monthly_range,
                value_render_option="FORMATTED_VALUE",
            )
            return monthly, []

    @staticmethod
    def _parse_highlights(rows: list[list[Any]]) -> list[CashFlowHighlight]:
        highlights: list[CashFlowHighlight] = []
        for row in rows[1:]:  # first row is the tab's own header
            label = str(_cell(row, 0)).strip()
            value = str(_cell(row, 1)).strip()
            if label and value:
                highlights.append(CashFlowHighlight(label=label, value=value))
        return highlights
