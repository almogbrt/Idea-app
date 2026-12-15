from __future__ import annotations

from app.agents.project_management.service import WorkspaceService
from app.agents.project_management.tools import (
    CreateClientTool,
    CreateThoughtTool,
    DeleteClientTool,
    GetClientDetailTool,
    UpdateClientTool,
)
from app.application.ports.agent_tool import Tool
from app.orchestrator.base_agent import BaseAgent


class ProjectManagementAgent(BaseAgent):
    name = "project_management"
    description = "Manages the user's client records. Tasks live in Trello (see the trello agent)."

    def __init__(self, service: WorkspaceService) -> None:
        self._service = service

    def get_tools(self) -> list[Tool]:
        # Projects and tasks moved to Trello: their in-app tools are no longer
        # offered to the chat, so a "new task" can't vanish into a hidden list.
        return [
            CreateClientTool(self._service),
            UpdateClientTool(self._service),
            DeleteClientTool(self._service),
            GetClientDetailTool(self._service),
            CreateThoughtTool(self._service),
        ]
