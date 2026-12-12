"""Reads the monthly projection from Almog's annual cash-flow plan sheet
(e.g. "תזרים IDEA 2027").

Unlike `cash_flow_adapter` (which needs a hand-made `IDEA_OS` tab), this reads
the plan's own `תזרים חודשי` tab directly. It is still layout-tolerant: rows
are matched by their label in column A, and month columns by an `MM/YYYY`
header, so adding/moving rows or columns, or a yearly total column, doesn't
break it. The `תמונת מצב` summary tab is passed through as label/value text.
"""

from __future__ import annotations

import contextlib
import re
import uuid
from datetime import UTC, datetime
from typing import Any

from app.agents.google_sheets.client import SheetsClient
from app.application.ports.cash_flow_forecast_port import CashFlowForecastPort
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.domain.entities import CashFlowForecast, CashFlowForecastMonth, CashFlowHighlight

logger = get_logger(__name__)

_MONTHLY_RANGE = "'תזרים חודשי'!A1:Z150"
_SUMMARY_RANGE = "'תמונת מצב'!A1:B40"
_DEFAULT_TITLE = "תחזית תזרים"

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
    def __init__(self, client: SheetsClient, spreadsheet_id: str, title: str = "") -> None:
        self._client = client
        self._spreadsheet_id = spreadsheet_id
        self._title = title or _DEFAULT_TITLE

    async def get_forecast(self, user_id: uuid.UUID) -> CashFlowForecast | None:
        if not self._spreadsheet_id:
            return None

        # Formatted pass for the month headers (they may be real dates in the
        # sheet, which UNFORMATTED_VALUE would turn into serial numbers);
        # unformatted pass for exact numeric values.
        formatted = await self._client.read_range(
            user_id, self._spreadsheet_id, _MONTHLY_RANGE, value_render_option="FORMATTED_VALUE"
        )
        raw = await self._client.read_range(
            user_id, self._spreadsheet_id, _MONTHLY_RANGE, value_render_option="UNFORMATTED_VALUE"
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
            months.append(CashFlowForecastMonth(month=month_label, **values))

        return CashFlowForecast(
            title=self._title,
            months=months,
            highlights=await self._read_highlights(user_id),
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

    async def _read_highlights(self, user_id: uuid.UUID) -> list[CashFlowHighlight]:
        """Best-effort: a missing or renamed summary tab shouldn't hide the
        monthly forecast."""
        try:
            rows = await self._client.read_range(
                user_id, self._spreadsheet_id, _SUMMARY_RANGE, value_render_option="FORMATTED_VALUE"
            )
        except ExternalServiceError:
            logger.warning("cash_flow_forecast.summary_tab_unreadable")
            return []

        highlights: list[CashFlowHighlight] = []
        for row in rows[1:]:  # first row is the tab's own header
            label = str(_cell(row, 0)).strip()
            value = str(_cell(row, 1)).strip()
            if label and value:
                highlights.append(CashFlowHighlight(label=label, value=value))
        return highlights
