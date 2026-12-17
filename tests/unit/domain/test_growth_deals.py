from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from app.domain.growth_deals import (
    Deal,
    DealCost,
    DealCostKind,
    DealStatus,
    PaymentLink,
    PaymentLinkKind,
    PaymentSource,
    deal_totals,
    link_kind_for_document,
    net_from_gross,
)

_NOW = datetime(2026, 12, 17, tzinfo=UTC)
_DEAL_ID = uuid.uuid4()


def _deal(price: str = "1000") -> Deal:
    return Deal(
        id=_DEAL_ID,
        user_id=uuid.uuid4(),
        client_id=uuid.uuid4(),
        title="x",
        price_net=Decimal(price),
        vat_rate=Decimal("0.18"),
        status=DealStatus.WON,
        created_at=_NOW,
        updated_at=_NOW,
    )


def _link(kind: PaymentLinkKind, net: str, **extra: object) -> PaymentLink:
    return PaymentLink(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        deal_id=_DEAL_ID,
        kind=kind,
        source=PaymentSource.MANUAL,
        amount_gross=Decimal(net) * Decimal("1.18"),
        amount_net=Decimal(net),
        paid_at=date(2026, 12, 1),
        created_at=_NOW,
        **extra,  # type: ignore[arg-type]
    )


def test_document_types_map_to_link_kinds() -> None:
    assert link_kind_for_document(400) == PaymentLinkKind.RECEIPT
    assert link_kind_for_document(320) == PaymentLinkKind.RECEIPT
    assert link_kind_for_document(330) == PaymentLinkKind.CREDIT
    assert link_kind_for_document(305) == PaymentLinkKind.INVOICE_REF
    assert link_kind_for_document(None) == PaymentLinkKind.INVOICE_REF


def test_net_from_gross_rounds_to_agorot() -> None:
    assert net_from_gross(Decimal("1180"), Decimal("0.18")) == Decimal("1000.00")
    assert net_from_gross(Decimal("100"), Decimal("0.18")) == Decimal("84.75")


def test_totals_ignore_invoices_archived_and_reconciled_entries() -> None:
    links = [
        _link(PaymentLinkKind.RECEIPT, "300"),
        _link(PaymentLinkKind.INVOICE_REF, "1000"),
        _link(PaymentLinkKind.RECEIPT, "300", reconciled_with_id=uuid.uuid4()),
        _link(PaymentLinkKind.RECEIPT, "50", archived_at=_NOW),
        _link(PaymentLinkKind.CREDIT, "100"),
    ]
    totals = deal_totals(_deal(), links, [], [])
    assert totals.collected_net == Decimal("300.00")
    assert totals.credited_net == Decimal("100.00")
    assert totals.value_net == Decimal("900.00")
    assert totals.balance_net == Decimal("600.00")
    assert totals.costs_net is None and totals.profit_net is None


def test_profit_only_with_costs() -> None:
    cost = DealCost(
        id=uuid.uuid4(),
        deal_id=_DEAL_ID,
        kind=DealCostKind.EXPENSE,
        amount_net=Decimal("250"),
        created_at=_NOW,
    )
    totals = deal_totals(_deal(), [], [], [cost])
    assert totals.costs_net == Decimal("250.00")
    assert totals.profit_net == Decimal("750.00")
