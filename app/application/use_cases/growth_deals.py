"""GROWTH stage 2: service catalog, deals, payment schedule, collection links
and delivery costs.

Financial sources of truth stay where they are: Green Invoice (read-only,
through the existing 5-minute cache of `FinanceOverviewUseCase`) and the
cash-flow sheet. Nothing here writes to Green Invoice. Collection per deal is
computed from *links* only:

- receipts (types 320/400) count as collection, invoices never do;
- a manual receipt stops counting once reconciled with the Green Invoice
  receipt it stands for, so the same money is never counted twice;
- one Green Invoice document can be split across deals, never beyond its
  own amount; the same document can't be linked to the same deal twice.

Deals are never physically deleted (cancel / archive instead), and a client
with deals can't be deleted (see `SqlAlchemyClientRepository.delete`).
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from app.application.ports.client_repository import ClientRepositoryPort
from app.application.ports.growth_deals_repository import GrowthDealsRepositoryPort
from app.application.ports.growth_repository import GrowthRepositoryPort
from app.application.ports.project_repository import ProjectRepositoryPort
from app.application.use_cases.finance_overview import FinanceOverviewUseCase
from app.application.use_cases.growth_crm import GrowthCrmUseCase
from app.core.exceptions import (
    ConflictError,
    ExternalServiceError,
    NotFoundError,
    ValidationError,
)
from app.domain.entities import IncomeRecord
from app.domain.growth import DEFAULT_VAT_RATE, LeadStatus
from app.domain.growth_deals import (
    DEFAULT_HOURLY_VALUE,
    DEFAULT_SERVICES,
    Deal,
    DealCost,
    DealCostKind,
    DealDetail,
    DealFilter,
    DealPage,
    DealStatus,
    DealWithTotals,
    PaymentCandidate,
    PaymentLink,
    PaymentLinkKind,
    PaymentScheduleItem,
    PaymentSource,
    Service,
    deal_totals,
    link_kind_for_document,
    money,
    net_from_gross,
)

_HOURLY_VALUE_SETTING = "hourly_value"
_OPEN_BALANCE_SCAN_LIMIT = 500


@dataclass(slots=True)
class OpenBalances:
    items: list[DealWithTotals]
    total_value_net: Decimal
    total_collected_net: Decimal
    total_balance_net: Decimal


class GrowthDealsUseCase:
    def __init__(
        self,
        deals: GrowthDealsRepositoryPort,
        growth: GrowthRepositoryPort,
        crm: GrowthCrmUseCase,
        clients: ClientRepositoryPort,
        projects: ProjectRepositoryPort,
        finance: FinanceOverviewUseCase | None,
    ) -> None:
        self._deals = deals
        self._growth = growth
        self._crm = crm
        self._clients = clients
        self._projects = projects
        self._finance = finance

    # --- service catalog ----------------------------------------------------
    async def list_services(
        self, user_id: uuid.UUID, include_inactive: bool = False
    ) -> list[Service]:
        return await self._deals.list_services(user_id, include_inactive)

    async def create_service(self, user_id: uuid.UUID, **fields: Any) -> Service:
        if await self._deals.get_service_by_code(user_id, fields["code"]) is not None:
            raise ConflictError("כבר קיים שירות עם הקוד הזה.")
        return await self._deals.create_service(user_id, **fields)

    async def update_service(
        self, user_id: uuid.UUID, service_id: uuid.UUID, **fields: Any
    ) -> Service:
        if "code" in fields:
            other = await self._deals.get_service_by_code(user_id, fields["code"])
            if other is not None and other.id != service_id:
                raise ConflictError("כבר קיים שירות עם הקוד הזה.")
        return await self._deals.update_service(user_id, service_id, **fields)

    async def load_default_services(self, user_id: uuid.UUID) -> list[Service]:
        """Idempotent: adds only the catalog entries whose code is missing,
        never overwrites a price the owner already edited."""
        for default in DEFAULT_SERVICES:
            if await self._deals.get_service_by_code(user_id, default.code) is None:
                await self._deals.create_service(
                    user_id,
                    code=default.code,
                    name=default.name,
                    list_price_net=default.list_price_net,
                    billing=default.billing,
                    default_months=default.default_months,
                    is_active=True,
                )
        return await self._deals.list_services(user_id, include_inactive=True)

    # --- deals --------------------------------------------------------------
    async def create_deal(self, user_id: uuid.UUID, **fields: Any) -> DealDetail:
        lead = None
        if fields.get("lead_id") is not None:
            lead = await self._growth.get_lead(user_id, fields["lead_id"])
            if lead is None:
                raise NotFoundError("Lead not found", details={"lead_id": str(fields["lead_id"])})
        client_id = fields.get("client_id") or (lead.client_id if lead else None)
        if client_id is None:
            raise ValidationError(
                "עסקה חייבת להיות משויכת ללקוח. קשר או המר את הליד ללקוח קודם."
            )
        await self._ensure_client(user_id, client_id)
        fields["client_id"] = client_id

        service = None
        if fields.get("service_id") is not None:
            service = await self._deals.get_service(user_id, fields["service_id"])
            if service is None:
                raise NotFoundError("Service not found")
        if fields.get("price_net") is None:
            if service is None or service.list_price_net is None:
                raise ValidationError("יש להזין מחיר לעסקה.")
            months = service.default_months or 1
            fields["price_net"] = money(service.list_price_net * months)
        if not fields.get("title"):
            if service is not None:
                fields["title"] = service.name
            elif lead is not None:
                fields["title"] = lead.business_name or lead.name
            if not fields.get("title"):
                raise ValidationError("יש להזין שם לעסקה.")

        # Attribution snapshot from the lead, unless given explicitly.
        if lead is not None:
            for key, value in (
                ("source", lead.source),
                ("campaign_id", lead.campaign_id),
                ("program_id", lead.program_id),
            ):
                if fields.get(key) is None:
                    fields[key] = value
        await self._ensure_program(user_id, fields.get("program_id"))
        await self._ensure_campaign(user_id, fields.get("campaign_id"))
        await self._ensure_project(user_id, fields.get("project_id"))
        if fields.get("vat_rate") is None:
            fields["vat_rate"] = await self._program_vat(user_id, fields.get("program_id"))

        status = DealStatus(fields.get("status") or DealStatus.OPEN)
        if status == DealStatus.CANCELLED:
            raise ValidationError("אפשר לבטל עסקה רק אחרי שנוצרה, עם סיבה.")
        fields["status"] = status
        if status in (DealStatus.WON, DealStatus.LOST) and fields.get("closed_at") is None:
            fields["closed_at"] = datetime.now(UTC)
        deal = await self._deals.create_deal(user_id, **fields)
        await self._sync_lead(user_id, deal)
        return await self.get_deal(user_id, deal.id)

    async def get_deal(self, user_id: uuid.UUID, deal_id: uuid.UUID) -> DealDetail:
        deal = await self._deal_or_raise(user_id, deal_id)
        schedule = await self._deals.list_schedule([deal.id])
        links = await self._deals.list_links(user_id, [deal.id])
        costs = await self._deals.list_costs([deal.id])
        return DealDetail(
            deal=deal,
            totals=deal_totals(deal, links, schedule, costs),
            schedule=schedule,
            links=links,
            costs=costs,
        )

    async def list_deals(
        self, user_id: uuid.UUID, deal_filter: DealFilter, limit: int, offset: int
    ) -> DealPage:
        deals, total = await self._deals.list_deals(user_id, deal_filter, limit, offset)
        return DealPage(items=await self._with_totals(user_id, deals), total=total)

    async def update_deal(
        self, user_id: uuid.UUID, deal_id: uuid.UUID, **fields: Any
    ) -> DealDetail:
        if "status" in fields:
            raise ValidationError("שינוי סטטוס נעשה דרך פעולת שינוי הסטטוס.")
        deal = await self._deal_or_raise(user_id, deal_id)
        if "client_id" in fields and fields["client_id"] != deal.client_id:
            links = await self._deals.list_links(user_id, [deal.id], include_archived=False)
            if links:
                raise ConflictError("אי אפשר להחליף לקוח בעסקה שכבר שויכו אליה תשלומים.")
            await self._ensure_client(user_id, fields["client_id"])
        await self._ensure_program(user_id, fields.get("program_id"))
        await self._ensure_campaign(user_id, fields.get("campaign_id"))
        await self._ensure_project(user_id, fields.get("project_id"))
        service_id = fields.get("service_id")
        if service_id is not None and await self._deals.get_service(user_id, service_id) is None:
            raise NotFoundError("Service not found")
        await self._deals.update_deal(user_id, deal_id, **fields)
        return await self.get_deal(user_id, deal_id)

    async def set_status(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        status: DealStatus,
        closed_at: datetime | None = None,
    ) -> DealDetail:
        deal = await self._deal_or_raise(user_id, deal_id)
        if status == DealStatus.CANCELLED:
            raise ValidationError("ביטול עסקה נעשה דרך פעולת הביטול, עם סיבה.")
        if deal.status == DealStatus.CANCELLED:
            raise ConflictError("אי אפשר לשנות סטטוס של עסקה שבוטלה.")
        fields: dict[str, Any] = {"status": status}
        if status == DealStatus.OPEN:
            fields["closed_at"] = None
        else:
            fields["closed_at"] = closed_at or deal.closed_at or datetime.now(UTC)
        updated = await self._deals.update_deal(user_id, deal_id, **fields)
        await self._sync_lead(user_id, updated)
        return await self.get_deal(user_id, deal_id)

    async def cancel_deal(
        self, user_id: uuid.UUID, deal_id: uuid.UUID, reason: str
    ) -> DealDetail:
        deal = await self._deal_or_raise(user_id, deal_id)
        if not reason.strip():
            raise ValidationError("חובה לציין סיבת ביטול.")
        if deal.status == DealStatus.CANCELLED:
            return await self.get_deal(user_id, deal_id)
        await self._deals.update_deal(
            user_id,
            deal_id,
            status=DealStatus.CANCELLED,
            cancelled_at=datetime.now(UTC),
            cancel_reason=reason.strip(),
        )
        return await self.get_deal(user_id, deal_id)

    async def archive_deal(
        self, user_id: uuid.UUID, deal_id: uuid.UUID, archived: bool
    ) -> DealDetail:
        await self._deal_or_raise(user_id, deal_id)
        await self._deals.update_deal(
            user_id, deal_id, archived_at=datetime.now(UTC) if archived else None
        )
        return await self.get_deal(user_id, deal_id)

    async def add_credit(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        amount_net: Decimal,
        credited_at: date,
        reference: str | None,
    ) -> DealDetail:
        """A credit entered by hand (e.g. before the credit note exists in
        Green Invoice). Reduces the deal's value; a Green Invoice credit
        note linked later can be reconciled with it like a manual receipt."""
        deal = await self._deal_or_raise(user_id, deal_id)
        if amount_net <= 0:
            raise ValidationError("סכום הזיכוי חייב להיות חיובי.")
        totals = (await self.get_deal(user_id, deal_id)).totals
        if amount_net > totals.value_net:
            raise ConflictError("הזיכוי גדול משווי העסקה שנותר.")
        await self._deals.create_link(
            user_id,
            deal_id=deal.id,
            kind=PaymentLinkKind.CREDIT,
            source=PaymentSource.MANUAL,
            amount_net=money(amount_net),
            amount_gross=money(amount_net * (Decimal(1) + deal.vat_rate)),
            paid_at=credited_at,
            reference=reference,
        )
        return await self.get_deal(user_id, deal_id)

    # --- schedule -----------------------------------------------------------
    async def set_schedule(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        items: list[tuple[date, Decimal, str | None]],
    ) -> DealDetail:
        await self._deal_or_raise(user_id, deal_id)
        if any(amount <= 0 for _, amount, _ in items):
            raise ValidationError("כל תשלום בלוח התשלומים חייב להיות חיובי.")
        await self._deals.replace_schedule(deal_id, sorted(items, key=lambda item: item[0]))
        return await self.get_deal(user_id, deal_id)

    # --- costs --------------------------------------------------------------
    async def add_cost(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        kind: DealCostKind,
        *,
        hours: Decimal | None = None,
        hourly_value: Decimal | None = None,
        amount_net: Decimal | None = None,
        description: str | None = None,
    ) -> DealCost:
        deal = await self._deal_or_raise(user_id, deal_id)
        if kind == DealCostKind.HOURS:
            if hours is None or hours <= 0:
                raise ValidationError("יש להזין מספר שעות חיובי.")
            if hourly_value is None:
                hourly_value = await self._hourly_value(user_id, deal.program_id)
            amount_net = money(hours * hourly_value)
        else:
            if amount_net is None or amount_net <= 0:
                raise ValidationError("יש להזין סכום הוצאה חיובי.")
            hours = hourly_value = None
        return await self._deals.add_cost(
            deal_id,
            kind=kind,
            hours=hours,
            hourly_value=hourly_value,
            amount_net=amount_net,
            description=description,
        )

    async def delete_cost(self, user_id: uuid.UUID, deal_id: uuid.UUID, cost_id: uuid.UUID) -> None:
        await self._deal_or_raise(user_id, deal_id)
        await self._deals.delete_cost(deal_id, cost_id)

    # --- collection ---------------------------------------------------------
    async def payment_candidates(
        self,
        user_id: uuid.UUID,
        from_date: date,
        to_date: date,
        client_id: uuid.UUID | None = None,
        only_unallocated: bool = True,
    ) -> list[PaymentCandidate]:
        records = await self._income(user_id, from_date, to_date)
        allocated = await self._allocated_gross(user_id, [r.id for r in records])
        suggestions: dict[uuid.UUID, list[uuid.UUID]] = {}
        candidates: list[PaymentCandidate] = []
        for record in records:
            if client_id is not None and record.matched_client_id != client_id:
                continue
            gross = _document_gross(record)
            used = allocated.get(record.id, Decimal(0))
            remaining = money(gross - used)
            if only_unallocated and remaining <= 0:
                continue
            suggested: list[uuid.UUID] = []
            if record.matched_client_id is not None:
                if record.matched_client_id not in suggestions:
                    suggestions[record.matched_client_id] = await self._open_deal_ids(
                        user_id, record.matched_client_id
                    )
                suggested = suggestions[record.matched_client_id]
            candidates.append(
                PaymentCandidate(
                    external_id=record.id,
                    document_type=record.document_type,
                    document_number=record.document_number,
                    kind=link_kind_for_document(record.document_type),
                    date=record.date,
                    amount_gross=gross,
                    allocated_gross=money(used),
                    remaining_gross=remaining,
                    client_name=record.client_name,
                    description=record.description,
                    matched_client_id=record.matched_client_id,
                    suggested_deal_ids=suggested,
                )
            )
        return candidates

    async def link_document(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        external_id: str,
        document_date: date,
        *,
        amount_gross: Decimal | None = None,
        amount_net: Decimal | None = None,
        schedule_item_id: uuid.UUID | None = None,
    ) -> PaymentLink:
        deal = await self._deal_or_raise(user_id, deal_id)
        await self._ensure_schedule_item(deal.id, schedule_item_id)
        records = await self._income(user_id, document_date, document_date)
        record = next((r for r in records if r.id == external_id), None)
        if record is None:
            raise NotFoundError(
                "המסמך לא נמצא בחשבונית ירוקה בתאריך הזה.",
                details={"external_id": external_id},
            )
        gross_total = _document_gross(record)
        existing = await self._deals.links_for_external(
            user_id, PaymentSource.GREEN_INVOICE, [external_id]
        )
        same_deal = next((link for link in existing if link.deal_id == deal.id), None)
        if same_deal is not None and same_deal.archived_at is None:
            raise ConflictError("המסמך הזה כבר משויך לעסקה.")
        used = sum(
            (link.amount_gross for link in existing if link.archived_at is None), Decimal(0)
        )
        remaining = gross_total - used
        gross = money(amount_gross if amount_gross is not None else remaining)
        if gross <= 0 or gross > remaining:
            raise ConflictError(
                "הסכום גבוה ממה שנותר לשיוך מהמסמך.",
                details={"remaining_gross": str(money(remaining))},
            )
        net = money(amount_net) if amount_net is not None else net_from_gross(gross, deal.vat_rate)
        fields: dict[str, Any] = {
            "kind": link_kind_for_document(record.document_type),
            "document_type": record.document_type,
            "document_number": record.document_number,
            "amount_gross": gross,
            "amount_net": net,
            "paid_at": _parse_date(record.date) or document_date,
            "schedule_item_id": schedule_item_id,
            "reference": record.description,
        }
        if same_deal is not None:  # archived earlier: restore instead of duplicating
            return await self._deals.update_link(
                user_id, same_deal.id, archived_at=None, reconciled_with_id=None, **fields
            )
        return await self._deals.create_link(
            user_id,
            deal_id=deal.id,
            source=PaymentSource.GREEN_INVOICE,
            external_id=external_id,
            **fields,
        )

    async def add_manual_payment(
        self,
        user_id: uuid.UUID,
        deal_id: uuid.UUID,
        *,
        amount_gross: Decimal,
        paid_at: date,
        amount_net: Decimal | None = None,
        reference: str | None = None,
        schedule_item_id: uuid.UUID | None = None,
    ) -> PaymentLink:
        """A receipt entered by hand, flagged as manual. It counts as
        collection until it's reconciled with the Green Invoice receipt."""
        deal = await self._deal_or_raise(user_id, deal_id)
        await self._ensure_schedule_item(deal.id, schedule_item_id)
        if amount_gross <= 0:
            raise ValidationError("סכום התשלום חייב להיות חיובי.")
        return await self._deals.create_link(
            user_id,
            deal_id=deal.id,
            kind=PaymentLinkKind.RECEIPT,
            source=PaymentSource.MANUAL,
            amount_gross=money(amount_gross),
            amount_net=(
                money(amount_net)
                if amount_net is not None
                else net_from_gross(amount_gross, deal.vat_rate)
            ),
            paid_at=paid_at,
            reference=reference,
            schedule_item_id=schedule_item_id,
        )

    async def reconcile(
        self, user_id: uuid.UUID, manual_link_id: uuid.UUID, with_link_id: uuid.UUID
    ) -> PaymentLink:
        manual = await self._link_or_raise(user_id, manual_link_id)
        target = await self._link_or_raise(user_id, with_link_id)
        if manual.source != PaymentSource.MANUAL:
            raise ValidationError("רק רשומה ידנית ניתנת להתאמה.")
        if target.source != PaymentSource.GREEN_INVOICE:
            raise ValidationError("יש להתאים מול מסמך מחשבונית ירוקה.")
        if manual.kind != target.kind:
            raise ValidationError("קבלה מותאמת מול קבלה, וזיכוי מול זיכוי.")
        if manual.deal_id != target.deal_id:
            raise ValidationError("שתי הרשומות חייבות להיות באותה עסקה.")
        if manual.archived_at is not None or target.archived_at is not None:
            raise ConflictError("אי אפשר להתאים רשומות שבוטל שיוכן.")
        return await self._deals.update_link(user_id, manual.id, reconciled_with_id=target.id)

    async def archive_link(self, user_id: uuid.UUID, link_id: uuid.UUID) -> PaymentLink:
        """Unlinks a document (kept for history). Manual entries that were
        reconciled with it count again, since their proof is gone."""
        link = await self._link_or_raise(user_id, link_id)
        for other in await self._deals.list_links(user_id, [link.deal_id]):
            if other.reconciled_with_id == link.id:
                await self._deals.update_link(user_id, other.id, reconciled_with_id=None)
        return await self._deals.update_link(
            user_id, link.id, archived_at=datetime.now(UTC), reconciled_with_id=None
        )

    async def open_balances(
        self, user_id: uuid.UUID, program_id: uuid.UUID | None = None
    ) -> OpenBalances:
        deals, _ = await self._deals.list_deals(
            user_id,
            DealFilter(statuses=[DealStatus.WON], program_id=program_id),
            _OPEN_BALANCE_SCAN_LIMIT,
            0,
        )
        items = [i for i in await self._with_totals(user_id, deals) if i.totals.balance_net > 0]
        items.sort(key=lambda i: i.totals.balance_net, reverse=True)
        return OpenBalances(
            items=items,
            total_value_net=money(sum((i.totals.value_net for i in items), Decimal(0))),
            total_collected_net=money(sum((i.totals.collected_net for i in items), Decimal(0))),
            total_balance_net=money(sum((i.totals.balance_net for i in items), Decimal(0))),
        )

    # --- helpers ------------------------------------------------------------
    async def _with_totals(self, user_id: uuid.UUID, deals: list[Deal]) -> list[DealWithTotals]:
        ids = [d.id for d in deals]
        schedule: dict[uuid.UUID, list[PaymentScheduleItem]] = defaultdict(list)
        links: dict[uuid.UUID, list[PaymentLink]] = defaultdict(list)
        costs: dict[uuid.UUID, list[DealCost]] = defaultdict(list)
        for item in await self._deals.list_schedule(ids):
            schedule[item.deal_id].append(item)
        for link in await self._deals.list_links(user_id, ids):
            links[link.deal_id].append(link)
        for cost in await self._deals.list_costs(ids):
            costs[cost.deal_id].append(cost)
        return [
            DealWithTotals(d, deal_totals(d, links[d.id], schedule[d.id], costs[d.id]))
            for d in deals
        ]

    async def _income(
        self, user_id: uuid.UUID, from_date: date, to_date: date
    ) -> list[IncomeRecord]:
        if self._finance is None:
            raise ExternalServiceError("חשבונית ירוקה לא מחוברת.")
        overview = await self._finance.get_overview(user_id, from_date, to_date)
        return overview.income

    async def _allocated_gross(
        self, user_id: uuid.UUID, external_ids: list[str]
    ) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = defaultdict(Decimal)
        for link in await self._deals.links_for_external(
            user_id, PaymentSource.GREEN_INVOICE, external_ids
        ):
            if link.archived_at is None and link.external_id is not None:
                totals[link.external_id] += link.amount_gross
        return totals

    async def _open_deal_ids(self, user_id: uuid.UUID, client_id: uuid.UUID) -> list[uuid.UUID]:
        deals, _ = await self._deals.list_deals(
            user_id,
            DealFilter(client_id=client_id, statuses=[DealStatus.WON, DealStatus.OPEN]),
            20,
            0,
        )
        return [d.id for d in deals]

    async def _sync_lead(self, user_id: uuid.UUID, deal: Deal) -> None:
        """A won deal moves its lead to "won" (with history), once."""
        if deal.status != DealStatus.WON or deal.lead_id is None:
            return
        lead = await self._growth.get_lead(user_id, deal.lead_id)
        if lead is not None and lead.status != LeadStatus.WON:
            await self._crm.change_status(user_id, lead.id, LeadStatus.WON, note="עסקה נסגרה")

    async def _program_vat(self, user_id: uuid.UUID, program_id: uuid.UUID | None) -> Decimal:
        if program_id is not None:
            program = await self._growth.get_program(user_id, program_id)
            if program is not None:
                return program.vat_rate
        return DEFAULT_VAT_RATE

    async def _hourly_value(self, user_id: uuid.UUID, program_id: uuid.UUID | None) -> Decimal:
        if program_id is not None:
            program = await self._growth.get_program(user_id, program_id)
            raw = program.settings.get(_HOURLY_VALUE_SETTING) if program else None
            if raw is not None:
                try:
                    return Decimal(str(raw))
                except ArithmeticError:
                    pass
        return DEFAULT_HOURLY_VALUE

    async def _deal_or_raise(self, user_id: uuid.UUID, deal_id: uuid.UUID) -> Deal:
        deal = await self._deals.get_deal(user_id, deal_id)
        if deal is None:
            raise NotFoundError("Deal not found", details={"deal_id": str(deal_id)})
        return deal

    async def _link_or_raise(self, user_id: uuid.UUID, link_id: uuid.UUID) -> PaymentLink:
        link = await self._deals.get_link(user_id, link_id)
        if link is None:
            raise NotFoundError("Payment not found", details={"id": str(link_id)})
        return link

    async def _ensure_schedule_item(
        self, deal_id: uuid.UUID, schedule_item_id: uuid.UUID | None
    ) -> None:
        if schedule_item_id is None:
            return
        items = await self._deals.list_schedule([deal_id])
        if all(item.id != schedule_item_id for item in items):
            raise NotFoundError("Scheduled payment not found")

    async def _ensure_client(self, user_id: uuid.UUID, client_id: uuid.UUID) -> None:
        client = await self._clients.get(client_id)
        if client is None or client.user_id != user_id:
            raise NotFoundError("Client not found", details={"client_id": str(client_id)})

    async def _ensure_project(self, user_id: uuid.UUID, project_id: uuid.UUID | None) -> None:
        if project_id is None:
            return
        project = await self._projects.get(project_id)
        if project is None or project.user_id != user_id:
            raise NotFoundError("Project not found", details={"project_id": str(project_id)})

    async def _ensure_program(self, user_id: uuid.UUID, program_id: uuid.UUID | None) -> None:
        if program_id is not None and await self._growth.get_program(user_id, program_id) is None:
            raise NotFoundError("Program not found", details={"program_id": str(program_id)})

    async def _ensure_campaign(self, user_id: uuid.UUID, campaign_id: uuid.UUID | None) -> None:
        if campaign_id is None:
            return
        if await self._growth.get_campaign(user_id, campaign_id) is None:
            raise NotFoundError("Campaign not found", details={"campaign_id": str(campaign_id)})


def _document_gross(record: IncomeRecord) -> Decimal:
    """Green Invoice amounts are floats; credits come in negative. A link
    always stores a positive amount — its `kind` carries the sign."""
    return money(abs(Decimal(str(record.amount))))


def _parse_date(raw: str) -> date | None:
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None
