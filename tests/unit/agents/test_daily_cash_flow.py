from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Any

from app.agents.google_sheets.daily_cash_flow import build_daily_cash_flow

NOW = datetime(2026, 12, 12, 8, 0, tzinfo=UTC)
TODAY = date(2026, 12, 12)

# Mirrors the "תזרים יומי" tab as created in the sheet.
_DAILY: list[list[Any]] = [
    ["יתרת עו״ש (מהבנק)", "-₪10,000", "נכון לתאריך", "10/12/2026"],
    ["הכנסות נלקחות אוטומטית מ'מעקב הכנסות'"],
    ["תיאור", "סכום", "יום בחודש או תאריך", "מחודש (MM/YYYY)", "עד חודש (MM/YYYY)", "הערות"],
    ["הלוואה 1", "350", "1", "", "", ""],
    ["הלוואה 2", "106", "1", "01/2027", "", ""],
    ["כרטיס אשראי", "1,618", "10", "", "04/2027", ""],
    ["כרטיס אשראי", "1,314", "10", "05/2027", "", ""],
    ["פרסום", "3000", "15/12/2026", "", "", "one-off"],
    ["ביטוח לאומי", "951", "11", "", "", "between balance date and today"],
    ["ריק", "", "5", "", "", ""],
]

# Mirrors "מעקב הכנסות": summary rows on top, header on row 5.
_INCOME: list[list[Any]] = [
    ['שולם החודש (לפני מע"מ)', "₪1,500"],
    ["דרישות פתוחות", "₪17,464"],
    [],
    [],
    ["לקוח", "שירות", "סוג", "מקור הלקוח", 'סכום לפני מע"מ', 'מע"מ', 'כולל מע"מ',
     "תאריך שליחת דרישת תשלום", "מועד לתשלום", "תאריך תשלום בפועל", "סטטוס"],
    ["עבד", "ליווי", "פרויקט", "", "₪13,000", "₪2,340", "₪15,340", "19/11/2026",
     "10/12/2026", "", "דרישה נשלחה"],
    ["קפה טוב", "הסמכה", "", "", "₪1,500", "₪270", "₪1,770", "11/11/2026",
     "15/12/2026", "11/12/2026", "שולם"],
    ["עבד", "ליווי", "פרויקט", "", "₪4,000", "₪720", "₪4,720", "01/12/2026",
     "31/12/2026", "", "צפוי"],
    ["אלכס", "ליווי", "פרויקט", "", "₪1,800", "₪324", "₪2,124", "01/12/2026",
     "20/12/2026", "", "צפוי"],
    ["ישן", "ליווי", "", "", "₪400", "₪72", "₪472", "", "01/11/2026", "05/11/2026", "שולם"],
]


def _build() -> Any:
    daily = build_daily_cash_flow(_DAILY, _INCOME, TODAY, 14, NOW)
    assert daily is not None
    return daily


def test_rolls_movements_since_balance_date_into_todays_opening() -> None:
    daily = _build()
    # -10,000 entered on 10/12, then 11/12: +1,770 paid (קפה טוב) and -951 (ביטוח לאומי).
    assert daily.opening_balance == -10000 + 1770 - 951
    assert daily.balance_entered is True
    assert daily.balance_date == date(2026, 12, 10)


def test_fifteen_days_from_today_with_dated_events() -> None:
    daily = _build()
    assert [d.day for d in daily.days][0] == TODAY
    assert len(daily.days) == 15
    by_day = {d.day: d for d in daily.days}
    assert by_day[date(2026, 12, 15)].outflow == 3000
    assert by_day[date(2026, 12, 20)].inflow == 2124
    assert by_day[date(2026, 12, 26)].closing_balance == daily.opening_balance + 15340 - 3000 + 2124
    # 31/12 is outside the 14-day window.
    assert all(e.description != "עבד · ליווי" for d in daily.days for e in d.events)


def test_overdue_unpaid_requests_listed_and_counted_today() -> None:
    daily = _build()
    assert [(e.description, e.amount) for e in daily.overdue] == [("עבד · ליווי", 15340)]
    today = daily.days[0]
    assert [(e.description, e.amount) for e in today.events] == [("עבד · ליווי (באיחור)", 15340)]
    assert today.closing_balance == daily.opening_balance + 15340
    assert daily.days[-1].closing_balance == daily.opening_balance + 15340 - 3000 + 2124


def test_recurring_charges_respect_month_range_and_short_months() -> None:
    daily = build_daily_cash_flow(_DAILY, [], date(2027, 1, 1), 40, NOW)
    assert daily is not None
    charges = {(e.day, e.description, e.amount) for d in daily.days for e in d.events}
    assert (date(2027, 1, 1), "הלוואה 2", -106) in charges
    assert (date(2027, 2, 1), "הלוואה 1", -350) in charges
    assert (date(2027, 1, 10), "כרטיס אשראי", -1618) in charges
    assert all(e.amount != -1314 for d in daily.days for e in d.events)


def test_missing_balance_is_flagged() -> None:
    rows = [["יתרת עו״ש (מהבנק)", "", "נכון לתאריך", ""], [], _DAILY[2], _DAILY[3]]
    daily = build_daily_cash_flow(rows, [], TODAY, 14, NOW)
    assert daily is not None
    assert daily.balance_entered is False
    assert daily.balance_date == TODAY
    assert daily.first_negative_day() is None


def test_charges_linked_to_monthly_plan_follow_its_monthly_values() -> None:
    monthly: list[list[Any]] = [
        [],
        ["סעיף", "12/2026", "01/2027", "02/2027"],
        ["פרסום", "₪0", "₪4,000", "₪4,000"],
        ["משיכת בעלים לפי שכר יעד ורזרבה", "₪7,000", "₪7,000", "₪3,652"],
    ]
    daily_rows: list[list[Any]] = [
        ["יתרה", "1000", "", "31/12/2026"],
        [],
        ["תיאור"],
        ["פרסום", "מהתזרים החודשי", "1"],
        ["משיכת בעלים", "מהתזרים החודשי", "5"],
        ["לא בתוכנית", "מהתזרים החודשי", "3"],
    ]
    daily = build_daily_cash_flow(
        daily_rows, [], date(2027, 1, 1), 40, NOW, monthly_rows=monthly
    )
    assert daily is not None
    charges = sorted((e.day, e.description, e.amount) for d in daily.days for e in d.events)
    assert charges == [
        (date(2027, 1, 1), "פרסום", -4000),
        (date(2027, 1, 5), "משיכת בעלים", -7000),
        (date(2027, 2, 1), "פרסום", -4000),
        (date(2027, 2, 5), "משיכת בעלים", -3652),
    ]


def test_day_of_month_auto_formatted_as_1900_date_still_works() -> None:
    rows: list[list[Any]] = [
        ["יתרה", "0", "", "12/12/2026"],
        [],
        ["תיאור"],
        ["ביטוח לאומי", "951", "14/1/1900"],
    ]
    daily = build_daily_cash_flow(rows, [], TODAY, 14, NOW)
    assert daily is not None
    charges = [(e.day, e.amount) for d in daily.days for e in d.events]
    assert charges == [(date(2026, 12, 15), -951)]


def test_plus_rows_are_income_linked_to_monthly_plan() -> None:
    monthly: list[list[Any]] = [
        [],
        ["סעיף", "12/2026", "01/2027"],
        ["הכנסות חד-פעמי", "₪14,219", "₪0"],
    ]
    rows: list[list[Any]] = [
        ["יתרה", "-21,435", "", "01/12/2026"],
        [],
        ["תיאור"],
        ["הכנסות חד-פעמי", "+מהתזרים החודשי", "10/12/2026"],
        ["החזר", "+500", "20/12/2026"],
    ]
    daily = build_daily_cash_flow(rows, [], TODAY, 14, NOW, monthly_rows=monthly)
    assert daily is not None
    # Received on 10/12 — before today, so it's in today's opening balance.
    assert daily.opening_balance == -21435 + 14219
    by_day = {d.day: d for d in daily.days}
    assert [(e.amount, e.kind) for e in by_day[date(2026, 12, 20)].events] == [(500, "income")]
