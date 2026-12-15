from __future__ import annotations

import uuid
from typing import Any

from app.application.ports.agent_tool import Tool, ToolExecutionContext
from app.application.ports.llm_gateway import LLMMessage, LLMResponse, LLMStopReason
from app.domain.entities import MessageRole, ToolCall, ToolResult
from app.orchestrator.agent_registry import AgentRegistry
from app.orchestrator.base_agent import BaseAgent
from app.orchestrator.intent_router import AWAITING_APPROVAL_PREFIX, IntentRouter
from tests.conftest import FakeAgentExecutionRepository, ScriptedLLMGateway

ARGS = {"to": "a@example.com", "subject": "s", "body": "b"}


class _SendEmailTool(Tool):
    name = "gmail_send_email"
    description = "send"
    parameters_schema: dict[str, Any] = {"type": "object", "properties": {}}
    agent_name = "gmail"

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def execute(self, arguments: dict[str, Any], context: ToolExecutionContext) -> ToolResult:
        self.sent.append(arguments)
        return ToolResult(tool_call_id="", tool_name=self.name, content="sent")


class _Agent(BaseAgent):
    name = "gmail"
    description = "gmail"

    def __init__(self, tool: _SendEmailTool) -> None:
        self._tool = tool

    def get_tools(self) -> list[Tool]:
        return [self._tool]


def _ctx() -> ToolExecutionContext:
    return ToolExecutionContext(
        user_id=uuid.uuid4(), conversation_id=uuid.uuid4(), correlation_id="t"
    )


def _send(call_id: str, args: dict[str, Any] | None = None) -> LLMResponse:
    return LLMResponse(
        content="",
        tool_calls=(ToolCall(id=call_id, tool_name="gmail_send_email", arguments=args or ARGS),),
        stop_reason=LLMStopReason.TOOL_USE,
    )


def _done(text: str = "ok") -> LLMResponse:
    return LLMResponse(content=text, tool_calls=(), stop_reason=LLMStopReason.END_TURN)


def _router(tool: _SendEmailTool, responses: list[LLMResponse]) -> IntentRouter:
    registry = AgentRegistry()
    registry.register(_Agent(tool))
    return IntentRouter(
        ScriptedLLMGateway(responses=responses), registry, FakeAgentExecutionRepository()
    )


def _proposal_turn(call_id: str = "c1") -> list[LLMMessage]:
    return [
        LLMMessage(role=MessageRole.USER, content="send Dana the offer"),
        LLMMessage(
            role=MessageRole.ASSISTANT,
            content="",
            tool_calls=(ToolCall(id=call_id, tool_name="gmail_send_email", arguments=ARGS),),
        ),
        LLMMessage(
            role=MessageRole.TOOL,
            content=f"{AWAITING_APPROVAL_PREFIX} not run",
            tool_call_id=call_id,
        ),
        LLMMessage(role=MessageRole.ASSISTANT, content="Send this? ..."),
    ]


async def test_first_call_is_held_not_executed() -> None:
    tool = _SendEmailTool()
    result = await _router(tool, [_send("c1"), _done("Send this?")]).route(
        system_prompt="s",
        conversation=[LLMMessage(role=MessageRole.USER, content="send Dana the offer")],
        context=_ctx(),
    )
    assert tool.sent == []
    held = result.trace_messages[1]
    assert held.content.startswith(AWAITING_APPROVAL_PREFIX)


async def test_same_call_runs_after_the_owners_next_message() -> None:
    tool = _SendEmailTool()
    conversation = [*_proposal_turn(), LLMMessage(role=MessageRole.USER, content="yes")]
    await _router(tool, [_send("c2"), _done()]).route(
        system_prompt="s", conversation=conversation, context=_ctx()
    )
    assert tool.sent == [ARGS]


async def test_changed_arguments_need_a_new_approval() -> None:
    tool = _SendEmailTool()
    conversation = [*_proposal_turn(), LLMMessage(role=MessageRole.USER, content="yes")]
    other = {**ARGS, "body": "different"}
    await _router(tool, [_send("c2", other), _done()]).route(
        system_prompt="s", conversation=conversation, context=_ctx()
    )
    assert tool.sent == []


async def test_old_proposal_does_not_count() -> None:
    tool = _SendEmailTool()
    conversation = [
        *_proposal_turn(),
        LLMMessage(role=MessageRole.USER, content="actually, what's on my calendar?"),
        LLMMessage(role=MessageRole.ASSISTANT, content="nothing"),
        LLMMessage(role=MessageRole.USER, content="ok send it"),
    ]
    await _router(tool, [_send("c2"), _done()]).route(
        system_prompt="s", conversation=conversation, context=_ctx()
    )
    assert tool.sent == []


async def test_approval_is_good_for_one_run() -> None:
    tool = _SendEmailTool()
    conversation = [*_proposal_turn(), LLMMessage(role=MessageRole.USER, content="yes")]
    await _router(tool, [_send("c2"), _send("c3"), _done()]).route(
        system_prompt="s", conversation=conversation, context=_ctx()
    )
    assert tool.sent == [ARGS]
