"""Edith tools for the GROWTH 60 module.

Results carry no phone or email: the model gets the name, business and
pipeline state, which is all a chat answer needs. Lookup errors are returned
as tool errors, not raised, so lead names never reach the error log.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from app.agents.growth.service import GrowthAgentService
from app.application.ports.agent_tool import Tool, ToolExecutionContext
from app.application.use_cases.growth_kpis import Dashboard
from app.core.exceptions import AppError
from app.domain.entities import ToolResult
from app.domain.growth import Lead, LeadActivityKind, LeadStatus
from app.domain.growth_kpi import KpiValue

AGENT_NAME = "growth"

_LEAD_PARAM = {
    "type": "string",
    "description": "The lead's name, business name or phone (or part of it).",
}


def _result(name: str, payload: Any, *, error: bool = False) -> ToolResult:
    content = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    return ToolResult(tool_call_id="", tool_name=name, content=content, is_error=error)


def _lead_json(lead: Lead) -> dict[str, Any]:
    return {
        "name": lead.name,
        "business": lead.business_name,
        "status": lead.status.value,
        "quality": lead.quality.value,
        "source": lead.source.value,
        "interest": lead.service_interest,
        "received_at": lead.received_at.isoformat(),
        "last_contact_at": lead.last_contact_at.isoformat() if lead.last_contact_at else None,
        "next_follow_up_at": (
            lead.next_follow_up_at.isoformat() if lead.next_follow_up_at else None
        ),
        "has_trello_card": lead.trello_card_id is not None,
    }


def _kpi(value: KpiValue) -> str | None:
    if value.value is not None:
        return str(value.value)
    return value.note


def _dashboard_json(board: Dashboard) -> dict[str, Any]:
    k = board.kpis
    return {
        "program": board.program.name,
        "period": board.period or "custom",
        "from": board.start.isoformat(),
        "to": board.end.isoformat(),
        "days_elapsed": board.days_elapsed,
        "days_remaining": board.days_remaining,
        "currency": "ILS, before VAT",
        "leads": k.leads,
        "leads_paid": k.leads_paid,
        "leads_organic": k.leads_organic,
        "relevant_leads": k.relevant_leads,
        "conversations": k.conversations,
        "deals_won": k.deals_won,
        "new_clients": k.new_clients,
        "deal_value": str(k.deal_value_net),
        "collected": str(k.collected_net),
        "media_spend": str(k.media_spend_net),
        "management_spend": str(k.management_spend_net),
        "cash_after_marketing": str(k.cash_after_marketing_net),
        "cpl": _kpi(k.cpl),
        "qualified_cpl": _kpi(k.qualified_cpl),
        "targets_version": board.targets_version,
        "attainment": [
            {
                "metric": a.metric.value,
                "actual": str(a.actual),
                "target": str(a.target),
                "ratio": str(a.ratio),
                "lower_is_better": a.lower_is_better,
            }
            for a in board.attainment
        ],
    }


def _parse_when(value: Any) -> datetime | None:
    if not value:
        return None
    when = datetime.fromisoformat(str(value))
    if when.tzinfo is None:
        raise ValueError("next_follow_up_at needs a timezone offset, e.g. +02:00.")
    return when


class _GrowthTool(Tool):
    agent_name = AGENT_NAME

    def __init__(self, service: GrowthAgentService) -> None:
        self._service = service

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        try:
            return await self._run(arguments, context)
        except (AppError, ValueError) as exc:
            return _result(self.name, str(exc), error=True)

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        raise NotImplementedError


class FindLeadTool(_GrowthTool):
    name = "growth_find_lead"
    description = (
        "Find GROWTH 60 leads by name, business name or phone, and show their pipeline "
        "status, quality, last contact and next follow-up. Use it before acting on a lead "
        "when it is unclear which lead the owner means."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"query": _LEAD_PARAM},
        "required": ["query"],
    }

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        leads, total = await self._service.find_leads(context.user_id, str(arguments["query"]))
        return _result(self.name, {"total": total, "leads": [_lead_json(x) for x in leads]})


class LogLeadActivityTool(_GrowthTool):
    name = "growth_log_activity"
    description = (
        "Record something that happened with a GROWTH 60 lead: a call, message, meeting, "
        "proposal or note. Calls, messages and meetings also update the lead's last contact. "
        "Optionally set the next follow-up date. This only records; it sends nothing."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "lead": _LEAD_PARAM,
            "kind": {"type": "string", "enum": [k.value for k in LeadActivityKind]},
            "summary": {"type": "string", "description": "What happened, in a sentence or two."},
            "next_follow_up_at": {
                "type": "string",
                "description": "Optional next follow-up, ISO 8601 with timezone offset.",
            },
        },
        "required": ["lead", "kind", "summary"],
    }

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        lead, activity = await self._service.log_activity(
            context.user_id,
            str(arguments["lead"]),
            LeadActivityKind(str(arguments["kind"])),
            str(arguments["summary"]),
            _parse_when(arguments.get("next_follow_up_at")),
        )
        return _result(
            self.name,
            {
                "logged": activity.kind.value,
                "lead": lead.name,
                "occurred_at": activity.occurred_at.isoformat(),
                "next_follow_up_at": arguments.get("next_follow_up_at"),
            },
        )


class UpdateLeadStatusTool(_GrowthTool):
    name = "growth_update_lead_status"
    description = (
        "Move a GROWTH 60 lead to another pipeline status. Every change is kept in the "
        "lead's history. 'lost' and 'not_relevant' need a reason; ask the owner if he "
        "didn't give one. To mark a deal as won with an amount, send the owner to the "
        "GROWTH screen: money is entered there, not in chat."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "lead": _LEAD_PARAM,
            "status": {"type": "string", "enum": [s.value for s in LeadStatus]},
            "reason": {
                "type": "string",
                "description": "Required for lost / not_relevant: why.",
            },
            "note": {"type": "string", "description": "Optional note for the history."},
        },
        "required": ["lead", "status"],
    }

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        before, lead = await self._service.change_status(
            context.user_id,
            str(arguments["lead"]),
            LeadStatus(str(arguments["status"])),
            arguments.get("note") or None,
            arguments.get("reason") or None,
        )
        return _result(
            self.name, {"lead": lead.name, "from": before.value, "to": lead.status.value}
        )


class OpenLeadFollowUpTool(_GrowthTool):
    name = "growth_open_follow_up"
    description = (
        "Open the follow-up card for a GROWTH 60 lead in Trello (list 'מעקב לידים'), once per "
        "lead. Only the name, business and interest go to Trello, never phone or email. Use "
        "this instead of trello_create_card for a lead's follow-up."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {"lead": _LEAD_PARAM},
        "required": ["lead"],
    }

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        lead, created = await self._service.open_follow_up(context.user_id, str(arguments["lead"]))
        return _result(self.name, {"lead": lead.name, "card_created": created})


class GrowthKpisTool(_GrowthTool):
    name = "growth_get_kpis"
    description = (
        "Get the GROWTH 60 dashboard numbers: leads, relevant leads, deals, collected, "
        "spend, CPL and target attainment. Money is ILS before VAT. Defaults to the active "
        "program and the whole program period."
    )
    parameters_schema: dict[str, Any] = {
        "type": "object",
        "properties": {
            "program": {
                "type": "string",
                "description": "Program name (optional; defaults to the active one).",
            },
            "period": {
                "type": "string",
                "description": "'program' (default) or 'month_1', 'month_2'.",
            },
        },
        "required": [],
    }

    async def _run(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        board = await self._service.dashboard(
            context.user_id,
            arguments.get("program") or None,
            str(arguments.get("period") or "program"),
        )
        return _result(self.name, _dashboard_json(board))
