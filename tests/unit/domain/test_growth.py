from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.domain.growth import (
    RELEVANT_STAGES,
    GrowthProgram,
    LeadStatus,
    ProgramStatus,
    normalize_email,
    normalize_phone,
)


@pytest.mark.parametrize(
    "raw",
    [
        "050-123 4567",
        "0501234567",
        "+972 50 123 4567",
        "972501234567",
        "00972501234567",
        " (050) 123-4567 ",
    ],
)
def test_normalize_phone_israeli_formats_agree(raw: str) -> None:
    assert normalize_phone(raw) == "+972501234567"


def test_normalize_phone_landline() -> None:
    assert normalize_phone("03-5551234") == "+97235551234"


def test_normalize_phone_keeps_foreign_international_numbers() -> None:
    assert normalize_phone("+33 6 12 34 56 78") == "+33612345678"


@pytest.mark.parametrize("raw", [None, "", "   ", "12345", "abc"])
def test_normalize_phone_rejects_non_numbers(raw: str | None) -> None:
    assert normalize_phone(raw) is None


def test_normalize_email() -> None:
    assert normalize_email("  Dana@Example.COM ") == "dana@example.com"
    assert normalize_email("  ") is None
    assert normalize_email(None) is None


def test_program_end_date_is_inclusive() -> None:
    now = datetime.now(UTC)
    program = GrowthProgram(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="GROWTH 60",
        start_date=date(2026, 12, 20),
        duration_days=60,
        status=ProgramStatus.ACTIVE,
        vat_rate=Decimal("0.18"),
        settings={},
        notes=None,
        created_at=now,
        updated_at=now,
    )
    assert program.end_date == date(2027, 2, 17)


def test_relevant_stages_start_at_relevant_and_exclude_exits() -> None:
    assert LeadStatus.RELEVANT in RELEVANT_STAGES
    assert LeadStatus.WON in RELEVANT_STAGES
    assert LeadStatus.CONTACTED not in RELEVANT_STAGES
    assert LeadStatus.LOST not in RELEVANT_STAGES
    assert LeadStatus.NOT_RELEVANT not in RELEVANT_STAGES
