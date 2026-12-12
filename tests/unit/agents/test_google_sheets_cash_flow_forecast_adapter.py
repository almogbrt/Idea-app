from __future__ import annotations

import uuid
from typing import Any

from app.agents.google_sheets.cash_flow_forecast_adapter import (
    GoogleSheetsCashFlowForecastAdapter,
)
from app.core.exceptions import ExternalServiceError

USER_ID = uuid.uuid4()
SHEET = "sheet-2027"

# Mirrors the real "תזרים חודשי" tab: blank first row, header row with
# MM/YYYY months plus a yearly total column, labels in column A.
_FORMATTED: list[list[Any]] = [
    [],
    ["סעיף", "11/2026", "12/2026", "01/2027", "סה״כ 2027"],
    ["יתרת פתיחה", "-₪20,873", "-₪21,435", "₪1,995", "₪1,995"],
    ['סה"כ תקבולים', "₪400", "₪38,173", "₪47,124", "₪47,124"],
    ["הוצאות"],
    ['סה"כ חיובים  בבנק', "", "₪1,614", "₪1,614", "₪19,372"],
    ['סה"כ תשלומים', "₪962", "₪14,743", "₪19,989", "₪196,934"],
    ["תזרים נטו", "-₪562", "₪23,430", "₪27,135", "-₪149,810"],
    ["יתרת עו״ש צפויה ", "-₪21,435", "₪1,995", "₪29,130", "-₪147,815"],
    ['הכנסה לאיזון (לפני מע"מ)', "₪951", "₪524", "₪15,777", "₪16,033"],
    ["מרווח מהמסגרת ", "-₪1,435", "₪21,995", "₪49,130", "-₪127,815"],
    ["סה״כ גבייה  (לפני מע״מ)", "₪400", "₪20,300", "₪1,800", "₪1,800"],
]
_RAW: list[list[Any]] = [
    [],
    ["סעיף", 46327, 46357, 46388, "סה״כ 2027"],
    ["יתרת פתיחה", -20873, -21435, 1995, 1995],
    ['סה"כ תקבולים', 400, 38173, 47124, 47124],
    ["הוצאות"],
    ['סה"כ חיובים  בבנק', "", 1614, 1614, 19372],
    ['סה"כ תשלומים', 962, 14743, 19989, 196934],
    ["תזרים נטו", -562, 23430, 27135, -149810],
    ["יתרת עו״ש צפויה ", -21435, 1995, 29130, -147815],
    ['הכנסה לאיזון (לפני מע"מ)', 951, 524, 15777, 16033],
    ["מרווח מהמסגרת ", -1435, 21995, 49130, -127815],
    ["סה״כ גבייה  (לפני מע״מ)", 400, 20300, 1800, 1800],
]
_SUMMARY: list[list[Any]] = [
    ["מתי חוזרים ל־IDEA", "תוצאה"],
    ["חודש חזרה אפשרי", "11/2028"],
    ["הוצאות עסק חודשיות", "8,336 ₪"],
    [],
    ["איך משתמשים?"],
    ["יעד יתרת בית", "-12,000 ₪"],
]


class _FakeSheets:
    def __init__(
        self, summary_error: bool = False, formatted: list[list[Any]] | None = None
    ) -> None:
        self.summary_error = summary_error
        self.formatted = _FORMATTED if formatted is None else formatted
        self.calls: list[tuple[str, str]] = []
        self.fail = False

    async def read_range(
        self,
        user_id: uuid.UUID,
        spreadsheet_id: str,
        cell_range: str,
        value_render_option: str = "FORMATTED_VALUE",
    ) -> list[list[Any]]:
        self.calls.append((cell_range, value_render_option))
        if self.fail:
            raise ExternalServiceError("Google API error during 'sheets.values.get': quota")
        if "תמונת מצב" in cell_range:
            if self.summary_error:
                raise ExternalServiceError("no such tab")
            return _SUMMARY
        return _RAW if value_render_option == "UNFORMATTED_VALUE" else self.formatted

    async def read_ranges(
        self,
        user_id: uuid.UUID,
        spreadsheet_id: str,
        cell_ranges: list[str],
        value_render_option: str = "FORMATTED_VALUE",
    ) -> list[list[list[Any]]]:
        # Like batchGet: any failing range fails the whole request.
        return [
            await self.read_range(user_id, spreadsheet_id, r, value_render_option)
            for r in cell_ranges
        ]


async def test_parses_months_by_header_and_rows_by_label() -> None:
    adapter = GoogleSheetsCashFlowForecastAdapter(_FakeSheets(), SHEET, "תזרים IDEA 2027")  # type: ignore[arg-type]

    forecast = await adapter.get_forecast(USER_ID)

    assert forecast is not None
    assert forecast.title == "תזרים IDEA 2027"
    assert [m.month for m in forecast.months] == ["11/2026", "12/2026", "01/2027"]
    dec = forecast.months[1]
    assert dec.opening_balance == -21435
    assert dec.total_receipts == 38173
    assert dec.total_payments == 14743  # not confused with "סה"כ חיובים בבנק"
    assert dec.projected_balance == 1995
    assert dec.breakeven_income == 524
    assert dec.credit_margin == 21995
    assert dec.collections == 20300
    assert forecast.first_negative_month() == "11/2026"
    lowest = forecast.lowest_balance_month()
    assert lowest is not None and lowest.month == "11/2026"


async def test_summary_tab_becomes_highlights_skipping_header_and_notes() -> None:
    adapter = GoogleSheetsCashFlowForecastAdapter(_FakeSheets(), SHEET)  # type: ignore[arg-type]

    forecast = await adapter.get_forecast(USER_ID)

    assert forecast is not None
    assert [(h.label, h.value) for h in forecast.highlights] == [
        ("חודש חזרה אפשרי", "11/2028"),
        ("הוצאות עסק חודשיות", "8,336 ₪"),
        ("יעד יתרת בית", "-12,000 ₪"),
    ]


async def test_missing_summary_tab_still_returns_forecast() -> None:
    adapter = GoogleSheetsCashFlowForecastAdapter(_FakeSheets(summary_error=True), SHEET)  # type: ignore[arg-type]

    forecast = await adapter.get_forecast(USER_ID)

    assert forecast is not None
    assert forecast.highlights == []
    assert len(forecast.months) == 3


async def test_not_configured_returns_none_without_reading() -> None:
    sheets = _FakeSheets()
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, "")  # type: ignore[arg-type]

    assert await adapter.get_forecast(USER_ID) is None
    assert sheets.calls == []


async def test_no_month_header_returns_none() -> None:
    sheets = _FakeSheets(formatted=[["סעיף", "ינואר"], ["יתרת עו״ש צפויה", "1"]])
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, SHEET)  # type: ignore[arg-type]

    assert await adapter.get_forecast(USER_ID) is None


async def test_concurrent_reads_share_one_fetch() -> None:
    import asyncio

    sheets = _FakeSheets()
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, SHEET)  # type: ignore[arg-type]

    first, second = await asyncio.gather(
        adapter.get_forecast(USER_ID), adapter.get_forecast(USER_ID)
    )

    assert first is second
    calls_after_one_fetch = len(sheets.calls)
    await adapter.get_forecast(USER_ID)
    assert len(sheets.calls) == calls_after_one_fetch


async def test_serves_last_good_read_as_stale_when_google_fails() -> None:
    from app.agents.google_sheets import cash_flow_forecast_adapter as module

    sheets = _FakeSheets()
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, SHEET)  # type: ignore[arg-type]
    good = await adapter.get_forecast(USER_ID)
    assert good is not None and good.stale is False

    sheets.fail = True
    original = module._FRESH_SECONDS
    module._FRESH_SECONDS = 0.0
    try:
        stale = await adapter.get_forecast(USER_ID)
    finally:
        module._FRESH_SECONDS = original

    assert stale is not None
    assert stale.stale is True
    assert stale.months == good.months


async def test_failure_without_previous_read_raises() -> None:
    import pytest

    sheets = _FakeSheets()
    sheets.fail = True
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, SHEET)  # type: ignore[arg-type]

    with pytest.raises(ExternalServiceError):
        await adapter.get_forecast(USER_ID)


async def test_hung_sheets_call_times_out_instead_of_blocking() -> None:
    import asyncio

    import pytest

    from app.agents.google_sheets import cash_flow_forecast_adapter as module

    class _Hanging(_FakeSheets):
        async def read_ranges(self, *args: Any, **kwargs: Any) -> list[list[list[Any]]]:
            await asyncio.sleep(10)
            return []

    adapter = GoogleSheetsCashFlowForecastAdapter(_Hanging(), SHEET)  # type: ignore[arg-type]
    original = module._LOAD_TIMEOUT_SECONDS
    module._LOAD_TIMEOUT_SECONDS = 0.05
    try:
        with pytest.raises(ExternalServiceError):
            await adapter.get_forecast(USER_ID)
    finally:
        module._LOAD_TIMEOUT_SECONDS = original


async def test_variable_draw_tab_uses_balance_after_withdrawal() -> None:
    formatted = [
        [],
        ["סעיף", "12/2026", "01/2027"],
        ["יתרת עו״ש צפויה ", "₪12,019", "₪24,291"],
        ["משיכת בעלים לפי שכר יעד ורזרבה", "₪7,000", "₪7,000"],
        ["יתרה  לאחר משיכה", "₪5,019", "₪17,291"],
    ]

    class _Sheets(_FakeSheets):
        async def read_range(
            self,
            user_id: uuid.UUID,
            spreadsheet_id: str,
            cell_range: str,
            value_render_option: str = "FORMATTED_VALUE",
        ) -> list[list[Any]]:
            self.calls.append((cell_range, value_render_option))
            if "תמונת מצב" in cell_range:
                return _SUMMARY
            return formatted

    sheets = _Sheets()
    adapter = GoogleSheetsCashFlowForecastAdapter(sheets, SHEET)  # type: ignore[arg-type]

    forecast = await adapter.get_forecast(USER_ID)

    assert forecast is not None
    assert [(m.projected_balance, m.owner_draw) for m in forecast.months] == [
        (5019, 7000),
        (17291, 7000),
    ]
    assert all("משיכה משתנה" in r for r, _ in sheets.calls if "תמונת" not in r)
