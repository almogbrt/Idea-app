"""Stage 3 pure calculations: periods, accrual, budget use, commitments and
target versions."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from app.domain.growth import GrowthProgram, ProgramStatus
from app.domain.growth_budget import (
    ExpensePaymentStatus,
    ExpenseType,
    MarketingExpense,
    TargetEntry,
    TargetMetric,
    accrued_in_window,
    budget_window,
    commitments,
    current_targets,
    is_valid_period,
    program_windows,
    target_history,
)

NOW = datetime(2026, 12, 17, tzinfo=UTC)
PROGRAM_ID = uuid.uuid4()


def _program(days: int = 60) -> GrowthProgram:
    return GrowthProgram(
        id=PROGRAM_ID,
        user_id=uuid.uuid4(),
        name="GROWTH 60",
        start_date=date(2027, 1, 1),
        duration_days=days,
        status=ProgramStatus.ACTIVE,
        vat_rate=Decimal("0.18"),
        settings={},
        notes=None,
        created_at=NOW,
        updated_at=NOW,
    )


def _expense(
    kind: ExpenseType,
    start: date,
    end: date,
    net: str,
    *,
    paid: str | None = None,
    charge: date | None = None,
    archived: bool = False,
) -> MarketingExpense:
    amount = Decimal(net)
    return MarketingExpense(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        program_id=PROGRAM_ID,
        expense_type=kind,
        period_start=start,
        period_end=end,
        amount_net=amount,
        vat_amount=(amount * Decimal("0.18")).quantize(Decimal("0.01")),
        created_at=NOW,
        updated_at=NOW,
        charge_date=charge,
        paid_amount=Decimal(paid) if paid is not None else None,
        archived_at=NOW if archived else None,
    )


def _target(metric: TargetMetric, period: str, value: str | None, version: int) -> TargetEntry:
    return TargetEntry(
        id=uuid.uuid4(),
        program_id=PROGRAM_ID,
        metric=metric,
        period=period,
        target_value=Decimal(value) if value is not None else None,
        version=version,
        created_at=NOW,
    )


def test_program_windows_are_program_then_30_day_months() -> None:
    windows = program_windows(_program())
    assert [(w.period, w.start, w.end) for w in windows] == [
        ("program", date(2027, 1, 1), date(2027, 3, 1)),
        ("month_1", date(2027, 1, 1), date(2027, 1, 30)),
        ("month_2", date(2027, 1, 31), date(2027, 3, 1)),
    ]
    assert [w.period for w in program_windows(_program(45))][-1] == "month_2"
    assert program_windows(_program(45))[-1].end == date(2027, 2, 14)


def test_valid_periods_follow_program_length() -> None:
    program = _program()
    assert is_valid_period("program", program)
    assert is_valid_period("month_2", program)
    assert not is_valid_period("month_3", program)
    assert not is_valid_period("week_1", program)


def test_accrual_spreads_by_day_over_the_service_period() -> None:
    fee = _expense(ExpenseType.MEDIA, date(2027, 1, 21), date(2027, 2, 9), "2000")  # 20 days
    assert accrued_in_window(fee, date(2027, 1, 1), date(2027, 1, 30)) == Decimal("1000.00")
    assert accrued_in_window(fee, date(2027, 1, 31), date(2027, 3, 1)) == Decimal("1000.00")
    assert accrued_in_window(fee, date(2027, 3, 2), date(2027, 4, 1)) == Decimal(0)
    one_day = _expense(ExpenseType.MEDIA, date(2027, 1, 5), date(2027, 1, 5), "99.99")
    assert accrued_in_window(one_day, date(2027, 1, 1), date(2027, 1, 30)) == Decimal("99.99")


def test_budget_overrun_is_flagged_per_line_and_month() -> None:
    program = _program()
    targets = current_targets(
        [
            _target(TargetMetric.BUDGET_MEDIA_NET, "month_1", "3000", 1),
            _target(TargetMetric.BUDGET_MANAGEMENT_NET, "month_1", "3000", 1),
            _target(TargetMetric.BUDGET_MEDIA_NET, "program", "6000", 1),
        ]
    )
    expenses = [
        _expense(ExpenseType.MEDIA, date(2027, 1, 1), date(2027, 1, 30), "3300"),
        _expense(ExpenseType.MANAGEMENT, date(2027, 1, 1), date(2027, 1, 30), "3000"),
        _expense(ExpenseType.CREATIVE, date(2027, 1, 10), date(2027, 1, 10), "500"),
        _expense(ExpenseType.MEDIA, date(2027, 1, 1), date(2027, 1, 30), "9999", archived=True),
    ]
    month_1 = budget_window(program_windows(program)[1], expenses, targets)
    media, management = month_1.lines
    assert media.accrued_net == Decimal("3300.00") and media.over_budget
    assert media.utilization == Decimal("1.1000")
    assert management.accrued_net == Decimal("3000.00") and not management.over_budget
    assert month_1.other_net == Decimal("500.00")
    assert month_1.total_accrued_net == Decimal("6800.00")
    assert month_1.total_budget_net == Decimal("6000.00")
    assert month_1.over_budget

    whole = budget_window(program_windows(program)[0], expenses, targets)
    assert whole.lines[0].budget_net == Decimal("6000")  # set on the program itself
    assert whole.lines[1].budget_net == Decimal("3000.00")  # sum of the months set

    month_2 = budget_window(program_windows(program)[2], expenses, targets)
    assert month_2.total_accrued_net == Decimal(0)
    assert month_2.total_budget_net is None and month_2.utilization is None
    assert not month_2.over_budget


def test_commitments_are_shown_apart_from_payments() -> None:
    today = date(2027, 1, 10)
    expenses = [
        _expense(
            ExpenseType.MANAGEMENT,
            date(2027, 1, 1),
            date(2027, 1, 30),
            "3000",
            paid="3540",
            charge=date(2027, 1, 1),
        ),
        _expense(
            ExpenseType.MEDIA,
            date(2027, 1, 1),
            date(2027, 1, 30),
            "1000",
            paid="500",
            charge=date(2027, 1, 5),
        ),
        _expense(
            ExpenseType.MANAGEMENT,
            date(2027, 1, 31),
            date(2027, 3, 1),
            "3000",
            charge=date(2027, 1, 15),
        ),
        _expense(
            ExpenseType.MEDIA,
            date(2027, 2, 1),
            date(2027, 2, 1),
            "100",
            charge=date(2027, 2, 20),
        ),
    ]
    assert expenses[0].payment_status is ExpensePaymentStatus.PAID
    assert expenses[1].payment_status is ExpensePaymentStatus.PARTIAL
    result = commitments(expenses, today, upcoming_days=7)
    assert result.committed_gross == Decimal("8378.00")
    assert result.paid_gross == Decimal("4040.00")
    assert result.unpaid_gross == Decimal("4338.00")
    assert [e.id for e in result.overdue] == [expenses[1].id]
    assert [e.id for e in result.upcoming] == [expenses[2].id]


def test_targets_are_versioned_and_latest_wins() -> None:
    entries = [
        _target(TargetMetric.LEADS, "program", "80", 1),
        _target(TargetMetric.CPL_NET, "program", "75", 1),
        _target(TargetMetric.LEADS, "program", "100", 2),
        _target(TargetMetric.CPL_NET, "program", None, 3),
    ]
    current = current_targets(entries)
    assert current.version == 3
    assert current.value(TargetMetric.LEADS, "program") == Decimal("100")
    assert current.value(TargetMetric.CPL_NET, "program") is None
    history = target_history(entries)
    assert [v.version for v in history] == [3, 2, 1]
    assert len(history[2].entries) == 2


def test_no_targets_means_version_zero() -> None:
    current = current_targets([])
    assert current.version == 0 and current.entries == []
