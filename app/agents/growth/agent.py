from __future__ import annotations

from app.agents.growth.service import GrowthAgentService
from app.agents.growth.tools import (
    FindLeadTool,
    GrowthKpisTool,
    LogLeadActivityTool,
    OpenLeadFollowUpTool,
    UpdateLeadStatusTool,
)
from app.application.ports.agent_tool import Tool
from app.orchestrator.base_agent import BaseAgent


class GrowthAgent(BaseAgent):
    name = "growth"
    description = (
        "GROWTH 60 sales module: find leads, log calls and meetings, move a lead's status, "
        "open its Trello follow-up, and read the KPI dashboard. Records only; sends nothing."
    )

    def __init__(self, service: GrowthAgentService) -> None:
        self._service = service

    def get_tools(self) -> list[Tool]:
        return [
            FindLeadTool(self._service),
            LogLeadActivityTool(self._service),
            UpdateLeadStatusTool(self._service),
            OpenLeadFollowUpTool(self._service),
            GrowthKpisTool(self._service),
        ]
