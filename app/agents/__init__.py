"""Agent auto-registration.

`register_all_agents` registers every built-in agent's tools into the
given `AgentRegistry` (owned by a `Container`). To add a brand-new agent
in the future: create `app/agents/<name>/{agent.py,tools.py,client.py}`,
then add one import + `registry.register(...)` line below — nothing in
the orchestrator, intent router, or API layer needs to change.
"""

from __future__ import annotations

from app.agents.growth.service import GrowthAgentService
from app.agents.project_management.service import WorkspaceService
from app.agents.whatsapp.service import WhatsAppService
from app.application.ports.trello_port import TrelloPort
from app.infrastructure.google.api_client_factory import GoogleApiClientFactory
from app.orchestrator.agent_registry import AgentRegistry


def register_all_agents(
    google_clients: GoogleApiClientFactory,
    workspace_service: WorkspaceService,
    whatsapp_service: WhatsAppService,
    trello: TrelloPort,
    registry: AgentRegistry,
    growth_service: GrowthAgentService | None = None,
) -> None:
    from app.agents.gmail.agent import GmailAgent
    from app.agents.google_calendar.agent import GoogleCalendarAgent
    from app.agents.google_drive.agent import GoogleDriveAgent
    from app.agents.google_sheets.agent import GoogleSheetsAgent
    from app.agents.project_management.agent import ProjectManagementAgent
    from app.agents.trello.agent import TrelloAgent
    from app.agents.whatsapp.agent import WhatsAppAgent

    registry.register(GoogleDriveAgent(google_clients))
    registry.register(GmailAgent(google_clients))
    registry.register(GoogleCalendarAgent(google_clients))
    registry.register(GoogleSheetsAgent(google_clients))
    registry.register(ProjectManagementAgent(workspace_service))
    registry.register(WhatsAppAgent(whatsapp_service))
    registry.register(TrelloAgent(trello))
    if growth_service is not None:
        from app.agents.growth.agent import GrowthAgent

        registry.register(GrowthAgent(growth_service))
