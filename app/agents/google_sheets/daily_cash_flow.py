"""Builds a day-by-day cash projection from two tabs of the cash-flow plan:

* `תזרים יומי` — the bank balance (B1) as of a date (D1), then one row per
  charge: description | amount | day-of-month or full date | from MM/YYYY |
  until MM/YYYY | notes. A day-of-month repeats every month in range; a full
  date is a one-off. An amount of "מהתזרים החודשי" takes that month's value
  from the monthly plan tab (row matched by the same description), so the
  daily view can't drift from the monthly plan. An amount starting with "+"
  (e.g. "+מהתזרים החודשי" or "+14219") is money coming in, not a charge.
* `מעקב הכנסות` — client payment requests. Unpaid rows land on their due
  date ("מועד לתשלום"); paid rows on their actual payment date. Unpaid rows
  already past due are listed as overdue and counted on today (labelled
  "באיחור") — Almog chases them, so they're expected now, not lost.

Everything between the balance date and today is rolled into today's opening
balance, so a balance entered a few days ago still projects correctly.

Pure functions (no I/O) so the rules are easy to test.
"""

from __future__ import annotations

import calendar
import contextlib
import re
from datetime import date, datetime, timedelta
from typing import Any

from app.domain.entities import DailyCashFlow, DailyCashFlowDay, DailyCashFlowEvent

DAILY_RANGE = "'תזרים יומי'!A1:F200"
INCOME_RANGE = "'מעקב הכנסות'!A1:P300"

FROM_MONTHLY = "מהתזרים החודשי"

_FIRST_CHARGE_ROW = 3  # 0-based: row 4 in the sheet, under the header row
_PAID_STATUS = "שולם"

_FULL_DATE = re.compile(r"^\s*(\d{1,2})[/.](\d{1,2})[/.](\d{2,4})\s*$")
_MONTH = re.compile(r"^\s*(\d{1,2})/(\d{4})\s*$")


def _text(raw: Any) -> str:
    text = str(raw).replace("״", '"').replace("”", '"').replace("“", '"')
    return " ".join(text.split())


def to_float(raw: Any) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    negative = (text.startswith("(") and text.endswith(")")) or "-" in text
    cleaned = re.sub(r"[₪,\s()\-]", "", text)
    with contextlib.suppress(ValueError):
        value = float(cleaned)
        return -value if negative else value
    return None


def parse_date(raw: Any) -> date | None:
    match = _FULL_DATE.match(str(raw))
    if not match:
        return None
    day, month, year = (int(g) for g in match.groups())
    if year < 100:
        year += 2000
    with contextlib.suppress(ValueError):
        return date(year, month, day)
    return None


def _parse_month(raw: Any) -> tuple[int, int] | None:
    match = _MONTH.match(str(raw))
    if not match:
        return None
    return int(match.group(2)), int(match.group(1))


def _cell(row: list[Any], index: int) -> Any:
    return row[index] if 0 <= index < len(row) else ""


def _months_between(start: date, end: date) -> list[tuple[int, int]]:
    months: list[tuple[int, int]] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        months.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


class MonthlyPlan:
    """Lookup into the monthly plan tab: (row label, month) → amount."""

    def __init__(self, rows: list[list[Any]]) -> None:
        self._months: dict[tuple[int, int], int] = {}
        self._rows: list[tuple[str, list[Any]]] = []
        for row in rows:
            columns = {
                parsed: index
                for index, cell in enumerate(row)
                if (parsed := _parse_month(cell)) is not None
            }
            if len(columns) >= 2:
                self._months = columns
                break
        for row in rows:
            if row and _text(row[0]):
                self._rows.append((_text(row[0]), row))

    def amount(self, description: str, year: int, month: int) -> float | None:
        column = self._months.get((year, month))
        if column is None:
            return None
        row = next((r for label, r in self._rows if label == description), None)
        if row is None:
            row = next((r for label, r in self._rows if label.startswith(description)), None)
        return None if row is None else to_float(_cell(row, column))


def _charge(
    description: str,
    amount: float | None,
    plan: MonthlyPlan | None,
    on: date,
    income: bool = False,
) -> float | None:
    """Signed amount for a date (negative charge, positive income): the fixed
    amount, or the monthly plan's value for that month when linked to it."""
    value = plan.amount(description, on.year, on.month) if plan is not None else amount
    if not value:
        return None
    return abs(value) if income else -abs(value)


def expand_charges(
    rows: list[list[Any]], start: date, end: date, plan: MonthlyPlan | None = None
) -> list[DailyCashFlowEvent]:
    """Charge rows → dated expense events within [start, end]."""
    events: list[DailyCashFlowEvent] = []
    for row in rows[_FIRST_CHARGE_ROW:]:
        description = _text(_cell(row, 0))
        raw_amount = _text(_cell(row, 1))
        income = raw_amount.startswith("+")
        raw_amount = raw_amount.lstrip("+").strip()
        kind = "income" if income else "expense"
        from_plan = raw_amount == FROM_MONTHLY
        amount = None if from_plan else to_float(raw_amount)
        when = _cell(row, 2)
        if not description or (not from_plan and not amount):
            continue

        one_off = parse_date(when)
        if one_off is not None and one_off.year < 1901:
            # Sheets auto-formatted a day-of-month as a date: 15 shows as
            # "14/1/1900" (serial day 15). Read it back as the day number.
            when = (one_off - date(1899, 12, 30)).days
            one_off = None
        if one_off is not None:
            value = _charge(description, amount, plan if from_plan else None, one_off, income)
            if value and start <= one_off <= end:
                events.append(DailyCashFlowEvent(one_off, description, value, kind))
            continue

        day_of_month = to_float(when)
        if day_of_month is None or not 1 <= day_of_month <= 31:
            continue
        first = _parse_month(_cell(row, 3))
        last = _parse_month(_cell(row, 4))
        for year, month in _months_between(start, end):
            if (first and (year, month) < first) or (last and (year, month) > last):
                continue
            # Day 31 in a 30-day month charges on the month's last day.
            day = min(int(day_of_month), calendar.monthrange(year, month)[1])
            occurrence = date(year, month, day)
            if not start <= occurrence <= end:
                continue
            value = _charge(
                description, amount, plan if from_plan else None, occurrence, income
            )
            if value:
                events.append(DailyCashFlowEvent(occurrence, description, value, kind))
    return events


def _find_income_columns(rows: list[list[Any]]) -> tuple[int, dict[str, int]] | None:
    for index, row in enumerate(rows):
        labels = [_text(c) for c in row]
        if "לקוח" in labels and any(label.startswith("מועד לתשלום") for label in labels):
            columns: dict[str, int] = {}
            for col, label in enumerate(labels):
                if label == "לקוח":
                    columns["client"] = col
                elif label == "שירות":
                    columns["service"] = col
                elif label.startswith('כולל מע"מ'):
                    columns["gross"] = col
                elif label.startswith('סכום לפני מע"מ'):
                    columns["net"] = col
                elif label.startswith("מועד לתשלום"):
                    columns["due"] = col
                elif label.startswith("תאריך תשלום בפועל"):
                    columns["paid_on"] = col
                elif label == "סטטוס":
                    columns["status"] = col
            return index, columns
    return None


def income_events(
    rows: list[list[Any]], after: date, end: date, today: date
) -> tuple[list[DailyCashFlowEvent], list[DailyCashFlowEvent]]:
    """→ (events in (after, end], overdue unpaid requests due before today)."""
    found = _find_income_columns(rows)
    if found is None:
        return [], []
    header_index, columns = found
    events: list[DailyCashFlowEvent] = []
    overdue: list[DailyCashFlowEvent] = []
    for row in rows[header_index + 1 :]:
        client = _text(_cell(row, columns.get("client", -1)))
        amount = to_float(_cell(row, columns.get("gross", -1)))
        if amount is None:
            amount = to_float(_cell(row, columns.get("net", -1)))
        if not client or not amount:
            continue
        service = _text(_cell(row, columns.get("service", -1)))
        description = f"{client} · {service}" if service else client

        paid_on = parse_date(_cell(row, columns.get("paid_on", -1)))
        paid = paid_on is not None or _text(_cell(row, columns.get("status", -1))) == _PAID_STATUS
        if paid:
            if paid_on is not None and after < paid_on <= end:
                events.append(DailyCashFlowEvent(paid_on, description, abs(amount), "income"))
            continue

        due = parse_date(_cell(row, columns.get("due", -1)))
        if due is None:
            continue
        if due < today:
            overdue.append(DailyCashFlowEvent(due, description, abs(amount), "income"))
        elif due <= end:
            events.append(DailyCashFlowEvent(due, description, abs(amount), "income"))
    return events, overdue


def build_daily_cash_flow(
    daily_rows: list[list[Any]],
    income_rows: list[list[Any]],
    today: date,
    horizon_days: int,
    fetched_at: datetime,
    sheet_url: str = "",
    monthly_rows: list[list[Any]] | None = None,
) -> DailyCashFlow | None:
    if not daily_rows:
        return None
    header = daily_rows[0] if daily_rows else []
    entered_balance = to_float(_cell(header, 1))
    balance_date = parse_date(_cell(header, 3)) or today
    if balance_date > today:
        balance_date = today
    end = today + timedelta(days=horizon_days)

    # Movements strictly after the balance date are not in the entered balance.
    first_counted = balance_date + timedelta(days=1)
    plan = MonthlyPlan(monthly_rows) if monthly_rows else None
    expenses = expand_charges(daily_rows, first_counted, end, plan)
    incomes, overdue = income_events(income_rows, balance_date, end, today)

    opening = entered_balance or 0.0
    by_day: dict[date, list[DailyCashFlowEvent]] = {}
    for late in overdue:
        by_day.setdefault(today, []).append(
            DailyCashFlowEvent(today, f"{late.description} (באיחור)", late.amount, "income")
        )
    for event in expenses + incomes:
        if event.day < today:
            opening += event.amount  # already happened since the balance date
        else:
            by_day.setdefault(event.day, []).append(event)

    days: list[DailyCashFlowDay] = []
    running = opening
    for offset in range(horizon_days + 1):
        day = today + timedelta(days=offset)
        day_events = sorted(by_day.get(day, []), key=lambda e: (e.kind != "income", e.amount))
        inflow = sum(e.amount for e in day_events if e.amount > 0)
        outflow = -sum(e.amount for e in day_events if e.amount < 0)
        running += inflow - outflow
        days.append(DailyCashFlowDay(day, inflow, outflow, running, day_events))

    return DailyCashFlow(
        opening_balance=opening,
        balance_date=balance_date,
        balance_entered=entered_balance is not None,
        days=days,
        overdue=sorted(overdue, key=lambda e: e.day),
        fetched_at=fetched_at,
        sheet_url=sheet_url,
    )
