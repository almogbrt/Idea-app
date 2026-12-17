"""Stage 4 KPI formulas against known numbers, zero denominators,
checkpoints and chart series."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from app.domain.growth import GrowthProgram, LeadQuality, ProgramStatus
from app.domain.growth_budget import (
    ExpenseType,
    MarketingExpense,
    TargetEntry,
    TargetMetric,
    current_targets,
)
from app.domain.growth_kpi import (
    Checkpoint,
    CollectionFact,
    DealFact,
    Facts,
    LeadFact,
    attainment,
    checkpoint_for,
    compute_kpis,
    cumulative_series,
    days_elapsed,
    program_weeks,
    to_json,
    weekly_series,
)

NOW = datetime(2027, 1, 1, tzinfo=UTC)
START = date(2027, 1, 1)
PROGRAM_ID = uuid.uuid4()
CLIENT = uuid.uuid4()


def _program() -> GrowthProgram:
    return GrowthProgram(
        id=PROGRAM_ID,
        user_id=uuid.uuid4(),
        name="GROWTH 60",
        start_date=START,
        duration_days=60,
        status=ProgramStatus.ACTIVE,
        vat_rate=Decimal("0.18"),
        settings={},
        notes=None,
        created_at=NOW,
        updated_at=NOW,
    )


def _expense(kind: ExpenseType, net: str, paid: str | None = None) -> MarketingExpense:
    amount = Decimal(net)
    return MarketingExpense(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        program_id=PROGRAM_ID,
        expense_type=kind,
        period_start=START,
        period_end=date(2027, 1, 30),
        amount_net=amount,
        vat_amount=amount * Decimal("0.18"),
        created_at=NOW,
        updated_at=NOW,
        paid_amount=Decimal(paid) if paid else None,
        paid_date=START if paid else None,
    )


def _lead(day: int, paid: bool, relevant: bool, won: bool) -> LeadFact:
    return LeadFact(uuid.uuid4(), date(2027, 1, day), paid, relevant, won, LeadQuality.HIGH)


def _facts() -> Facts:
    return Facts(
        leads=[
            _lead(2, paid=True, relevant=True, won=True),
            _lead(3, paid=True, relevant=True, won=False),
            _lead(4, paid=True, relevant=False, won=False),
            _lead(5, paid=False, relevant=True, won=True),
        ],
        deals=[
            DealFact(uuid.uuid4(), CLIENT, date(2027, 1, 10), Decimal("3900"), True, True),
            DealFact(uuid.uuid4(), CLIENT, date(2027, 1, 20), Decimal("500"), False, False),
        ],
        collections=[
            CollectionFact(date(2027, 1, 15), Decimal("1000")),
            CollectionFact(date(2027, 2, 5), Decimal("500")),
        ],
        conversations=[date(2027, 1, 5), date(2027, 1, 6), date(2027, 2, 1)],
        expenses=[
            _expense(ExpenseType.MEDIA, "300"),
            _expense(ExpenseType.MANAGEMENT, "3000", paid="3540"),
        ],
    )


def test_every_formula_against_known_numbers() -> None:
    k = compute_kpis(_facts(), START, date(2027, 1, 30))
    assert (k.leads, k.leads_paid, k.leads_organic) == (4, 3, 1)
    assert (k.relevant_leads, k.relevant_paid, k.conversations) == (3, 2, 2)
    assert (k.deals_won, k.new_clients) == (2, 1)
    assert k.deal_value_net == Decimal("4400.00")
    assert k.deal_value_paid_net == Decimal("3900.00")
    assert k.collected_net == Decimal("1000.00")
    assert k.media_spend_net == Decimal("300.00")
    assert k.management_spend_net == Decimal("3000.00")
    assert k.marketing_spend_net == Decimal("3300.00")
    assert k.marketing_paid_net == Decimal("3000.00")
    assert k.cash_after_marketing_net == Decimal("-2000.00")
    assert k.cpl.value == Decimal("100.00")
    assert k.qualified_cpl.value == Decimal("150.00")
    assert k.cac.value == Decimal("3300.00")
    assert k.cost_per_deal.value == Decimal("1650.00")
    assert k.relevance_rate.value == Decimal("0.7500")
    assert k.conversion_rate.value == Decimal("0.5000")
    assert k.roas.value == Decimal("13.0000")
    assert k.value_to_investment.value == Decimal("1.3333")
    assert k.lead_quality["high"] == 4


def test_zero_leads_shows_missing_not_zero() -> None:
    k = compute_kpis(_facts(), date(2027, 3, 1), date(2027, 3, 1))
    assert k.leads == 0
    for value in (k.cpl, k.qualified_cpl, k.cac, k.relevance_rate, k.conversion_rate, k.roas):
        assert value.value is None and value.note
    assert compute_kpis(Facts(), START, START).value_to_investment.value is None


def test_attainment_uses_targets_in_force() -> None:
    def t(metric: TargetMetric, value: str, version: int) -> TargetEntry:
        return TargetEntry(
            uuid.uuid4(), PROGRAM_ID, metric, "month_1", Decimal(value), version, NOW
        )

    targets = current_targets(
        [
            t(TargetMetric.LEADS, "80", 1),
            t(TargetMetric.LEADS, "8", 2),
            t(TargetMetric.CPL_NET, "75", 1),
        ]
    )
    k = compute_kpis(_facts(), START, date(2027, 1, 30))
    rows = {r.metric: r for r in attainment(k, targets, "month_1")}
    assert rows[TargetMetric.LEADS].ratio == Decimal("0.5000")
    cpl = rows[TargetMetric.CPL_NET]
    assert cpl.lower_is_better and cpl.ratio == Decimal("1.3333")
    assert TargetMetric.DEAL_VALUE_NET not in rows


def test_checkpoints_fall_in_weeks_14_30_60() -> None:
    program = _program()
    weeks = program_weeks(program)
    assert len(weeks) == 9 and weeks[-1].end == date(2027, 3, 1)
    found = {checkpoint_for(program, w.start, w.end) for w in weeks}
    assert found == {Checkpoint.NONE, Checkpoint.DAY_14, Checkpoint.DAY_30, Checkpoint.DAY_60}
    assert checkpoint_for(program, weeks[1].start, weeks[1].end) is Checkpoint.DAY_14
    assert days_elapsed(program, date(2026, 12, 1)) == 0
    assert days_elapsed(program, date(2027, 5, 1)) == 60


def test_series_and_snapshot_json() -> None:
    program = _program()
    targets = current_targets(
        [
            TargetEntry(
                uuid.uuid4(),
                PROGRAM_ID,
                TargetMetric.DEAL_VALUE_NET,
                "program",
                Decimal("36000"),
                1,
                NOW,
            )
        ]
    )
    weekly = weekly_series(_facts(), program, date(2027, 1, 16))
    assert [w.week for w in weekly] == [1, 2, 3]
    assert weekly[1].deal_value_net == Decimal("3900.00")
    points = cumulative_series(_facts(), program, targets, date(2027, 1, 20))
    assert len(points) == 20
    assert points[0].deal_value_target == Decimal("600.00")
    assert points[-1].deal_value_net == Decimal("4400.00")
    assert points[-1].collected_target is None
    snap = to_json(compute_kpis(_facts(), START, date(2027, 1, 30)))
    assert snap["cpl"] == {"value": "100.00", "note": None}
    assert snap["start"] == "2027-01-01"
