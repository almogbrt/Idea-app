"""Intent Router: LLM-driven, function-calling based command routing.

There is deliberately no regex, no keyword table, and no if/elif chain of
intents anywhere in this module. The LLM is given the full set of tool
schemas exposed by every registered agent and decides — via native
function/tool calling — which tool(s), if any, to invoke, in a loop until
it produces a final natural-language answer.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.application.ports.agent_execution_repository import AgentExecutionRepositoryPort
from app.application.ports.agent_tool import ToolExecutionContext
from app.application.ports.llm_gateway import LLMGatewayPort, LLMMessage, LLMStopReason
from app.core.exceptions import ExternalServiceError
from app.core.logging import get_logger
from app.domain.entities import AgentExecution, ExecutionStatus, MessageRole, ToolCall, ToolResult
from app.orchestrator.agent_registry import AgentRegistry

logger = get_logger(__name__)

MAX_TOOL_ITERATIONS = 8

# Actions that leave the system or can't be taken back. The router never runs
# one of these on the model's word alone: the first call only returns a
# preview, and the exact same call runs only after the owner's *next* message
# (the model must judge that message to be a yes).
APPROVAL_REQUIRED_TOOLS = frozenset(
    {
        "gmail_send_email",
        "whatsapp_send_message",
        "calendar_delete_event",
        "drive_share_file",
        "workspace_delete_client",
        "trello_archive_card",
    }
)
AWAITING_APPROVAL_PREFIX = "AWAITING_APPROVAL:"


def _call_key(tool_name: str, arguments: dict[str, object]) -> str:
    return tool_name + json.dumps(arguments, sort_keys=True, ensure_ascii=False, default=str)


def approved_call_keys(conversation: list[LLMMessage]) -> set[str]:
    """Calls held for approval in the assistant turn right before the owner's
    latest message. Older proposals don't count: the owner's reply must come
    directly after the proposal it approves."""
    users = [i for i, m in enumerate(conversation) if m.role == MessageRole.USER]
    if len(users) < 2:
        return set()
    start, end = users[-2], users[-1]
    calls = {
        call.id: call
        for m in conversation[start:end]
        if m.role == MessageRole.ASSISTANT
        for call in m.tool_calls
    }
    keys: set[str] = set()
    for m in conversation[start:end]:
        if m.role != MessageRole.TOOL or not m.content.startswith(AWAITING_APPROVAL_PREFIX):
            continue
        call = calls.get(m.tool_call_id or "")
        if call is not None:
            keys.add(_call_key(call.tool_name, call.arguments))
    return keys


@dataclass(slots=True)
class RoutingResult:
    reply: str
    tool_calls_made: list[ToolCall] = field(default_factory=list)
    trace_messages: list[LLMMessage] = field(default_factory=list)
    """The assistant/tool_use + tool/tool_result messages appended during the
    loop, in order. Anthropic's API requires every tool_use block to be
    followed immediately by its tool_result — collapsing a multi-tool-call
    turn into a single summary message (as the caller used to do) breaks
    that invariant the next time this conversation's history is replayed.
    The caller must persist these individually, in order, alongside its own
    final assistant reply message."""


class IntentRouter:
    def __init__(
        self,
        llm_gateway: LLMGatewayPort,
        agent_registry: AgentRegistry,
        agent_execution_repository: AgentExecutionRepositoryPort,
    ) -> None:
        self._llm = llm_gateway
        self._registry = agent_registry
        self._executions = agent_execution_repository

    async def route(
        self,
        *,
        system_prompt: str,
        conversation: list[LLMMessage],
        context: ToolExecutionContext,
    ) -> RoutingResult:
        messages = list(conversation)
        tools = self._registry.all_tool_definitions()
        tool_calls_made: list[ToolCall] = []
        trace_messages: list[LLMMessage] = []
        approved = approved_call_keys(messages)

        for iteration in range(MAX_TOOL_ITERATIONS):
            response = await self._llm.generate(
                system_prompt=system_prompt, messages=messages, tools=tools
            )

            if response.stop_reason != LLMStopReason.TOOL_USE:
                return RoutingResult(
                    reply=response.content,
                    tool_calls_made=tool_calls_made,
                    trace_messages=trace_messages,
                )

            if not response.tool_calls:
                logger.warning("tool_use_stop_reason_without_tool_calls", iteration=iteration)
                return RoutingResult(
                    reply=response.content,
                    tool_calls_made=tool_calls_made,
                    trace_messages=trace_messages,
                )

            assistant_message = LLMMessage(
                role=MessageRole.ASSISTANT,
                content=response.content,
                tool_calls=response.tool_calls,
            )
            messages.append(assistant_message)
            trace_messages.append(assistant_message)

            for call in response.tool_calls:
                result = self._hold_for_approval(call, approved)
                if result is None:
                    result = await self._execute_tool(call, context)
                tool_calls_made.append(call)
                tool_message = LLMMessage(
                    role=MessageRole.TOOL,
                    content=result.content,
                    tool_call_id=call.id,
                )
                messages.append(tool_message)
                trace_messages.append(tool_message)

        logger.error("max_tool_iterations_exceeded", conversation_id=str(context.conversation_id))
        raise ExternalServiceError(
            "Edith could not complete the request within the allowed tool-call budget."
        )

    @staticmethod
    def _hold_for_approval(call: ToolCall, approved: set[str]) -> ToolResult | None:
        """`None` lets the call run; otherwise a result telling the model to
        ask the owner first. Each approval is good for one run."""
        if call.tool_name not in APPROVAL_REQUIRED_TOOLS:
            return None
        key = _call_key(call.tool_name, call.arguments)
        if key in approved:
            approved.discard(key)
            return None
        logger.info("tool_held_for_approval", tool=call.tool_name)
        return ToolResult(
            tool_call_id=call.id,
            tool_name=call.tool_name,
            content=(
                f"{AWAITING_APPROVAL_PREFIX} NOT executed. This action needs the owner's explicit "
                "approval. Show the owner exactly what will happen (recipient, subject and full "
                "text / which event / which file and with whom / which card) and ask for a yes. "
                "Only if the owner's next message approves it, call this tool again with exactly "
                "the same arguments. If anything changes, propose again."
            ),
        )

    async def _execute_tool(self, call: ToolCall, context: ToolExecutionContext) -> ToolResult:
        tool = self._registry.get_tool(call.tool_name)
        started = time.monotonic()
        try:
            result = await tool.execute(call.arguments, context)
            status = ExecutionStatus.ERROR if result.is_error else ExecutionStatus.SUCCESS
        except Exception as exc:  # noqa: BLE001 - tool failures must not crash the loop
            logger.error("tool_execution_failed", tool=call.tool_name, error=str(exc))
            result = ToolResult(
                tool_call_id=call.id,
                tool_name=call.tool_name,
                content=f"Tool '{call.tool_name}' failed: {exc}",
                is_error=True,
            )
            status = ExecutionStatus.ERROR
        latency_ms = int((time.monotonic() - started) * 1000)

        await self._executions.record(
            AgentExecution(
                id=uuid.uuid4(),
                user_id=context.user_id,
                agent_name=tool.agent_name,
                tool_name=call.tool_name,
                input=call.arguments,
                output={"content": result.content, "is_error": result.is_error},
                status=status,
                latency_ms=latency_ms,
                created_at=datetime.now(UTC),
            )
        )
        return result
