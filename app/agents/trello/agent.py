from __future__ import annotations

from app.agents.trello.tools import (
    AddTrelloTaskTool,
    ArchiveTrelloCardTool,
    CompleteTrelloCardTool,
    CompleteTrelloTaskTool,
    CreateTrelloCardTool,
    CreateTrelloListTool,
    GetTrelloBoardTool,
    MoveTrelloCardTool,
)
from app.application.ports.agent_tool import Tool
from app.application.ports.trello_port import TrelloPort
from app.orchestrator.base_agent import BaseAgent


class TrelloAgent(BaseAgent):
    name = "trello"
    description = "Reads and manages tasks on the owner's Trello board (the source of truth)."

    def __init__(self, trello: TrelloPort) -> None:
        self._trello = trello

    def get_tools(self) -> list[Tool]:
        return [
            GetTrelloBoardTool(self._trello),
            CreateTrelloCardTool(self._trello),
            AddTrelloTaskTool(self._trello),
            CompleteTrelloTaskTool(self._trello),
            CreateTrelloListTool(self._trello),
            MoveTrelloCardTool(self._trello),
            CompleteTrelloCardTool(self._trello),
            ArchiveTrelloCardTool(self._trello),
        ]
