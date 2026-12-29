from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.agents import (
    AgentContext,
    AgentDecision,
    ToolCall,
    ToolRegistry,
    ToolResult,
    ToolSpec,
    decide_with_llm,
)
from app.core.exceptions import AgentDecisionError, LLMProviderError
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMMessage, LLMRequest


class SumArgs(BaseModel):
    a: int
    b: int = 0


class ScriptedProvider(BaseLLMProvider):
    """Returns canned decisions and records every prompt it was given."""

    def __init__(self, replies: list):
        self.replies = list(replies)
        self.seen: list[list[LLMMessage]] = []

    async def generate(self, request: LLMRequest):
        raise AssertionError("the protocol must use generate_structured")

    async def generate_structured(self, request: LLMRequest, schema):
        self.seen.append(list(request.messages))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


async def sum_handler(args: SumArgs, ctx: AgentContext) -> ToolResult:
    return ToolResult(tool="sum", ok=True, summary=f"The answer is {args.a + args.b}.")


async def broken_handler(args: SumArgs, ctx: AgentContext) -> ToolResult:
    raise RuntimeError("disk on fire")


@pytest.fixture
def registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(ToolSpec(name="sum", description="adds two numbers", arguments=SumArgs, handler=sum_handler))
    reg.register(ToolSpec(name="broken", description="always fails", arguments=SumArgs, handler=broken_handler))
    return reg


@pytest.fixture
def ctx() -> AgentContext:
    return AgentContext(db=None, user_id="u1", project_id="p1", message="add things")


async def test_a_valid_call_runs_and_reports(registry, ctx):
    result = await registry.run(ToolCall(name="sum", arguments={"a": 2, "b": 3}), ctx)
    assert result.ok
    assert result.summary == "The answer is 5."


async def test_an_unknown_tool_is_a_readable_failure(registry, ctx):
    result = await registry.run(ToolCall(name="teleport", arguments={}), ctx)
    assert not result.ok
    assert "no tool called teleport" in result.error


async def test_wrong_arguments_are_a_readable_failure(registry, ctx):
    result = await registry.run(ToolCall(name="sum", arguments={"a": "not a number"}), ctx)
    assert not result.ok
    assert "wrong arguments" in result.error
    assert "a" in result.error


async def test_a_tool_that_raises_does_not_take_the_conversation_down(registry, ctx):
    result = await registry.run(ToolCall(name="broken", arguments={"a": 1}), ctx)
    assert not result.ok
    assert "was skipped" in result.error


def test_problems_with_flags_unknown_tools_and_bad_arguments(registry):
    decision = AgentDecision(
        calls=[ToolCall(name="nope", arguments={}), ToolCall(name="sum", arguments={"a": "x"})]
    )
    problems = registry.problems_with(decision)
    assert len(problems) == 2
    assert "no tool called 'nope'" in problems[0]
    assert "sum" in problems[1]


def test_the_menu_names_every_tool_and_its_required_fields(registry):
    menu = registry.menu()
    assert "sum(a: int (required), b: int) - adds two numbers" in menu
    assert "broken" in menu


async def test_a_first_valid_decision_is_accepted(registry):
    provider = ScriptedProvider([AgentDecision(calls=[ToolCall(name="sum", arguments={"a": 1})])])
    decision = await decide_with_llm(provider, registry, "add one", [])
    assert decision.calls[0].name == "sum"
    assert len(provider.seen) == 1


async def test_a_bad_decision_is_retried_with_the_problem_spelled_out(registry):
    provider = ScriptedProvider(
        [
            AgentDecision(calls=[ToolCall(name="sum", arguments={"a": "oops"})]),
            AgentDecision(calls=[ToolCall(name="sum", arguments={"a": 4})]),
        ]
    )
    decision = await decide_with_llm(provider, registry, "add four", [])
    assert decision.calls[0].arguments == {"a": 4}
    assert len(provider.seen) == 2
    retry_prompt = provider.seen[1][-1].content
    assert "could not be used" in retry_prompt
    assert "wrong arguments" in retry_prompt


async def test_unparseable_model_output_is_retried_too(registry):
    provider = ScriptedProvider(
        [
            LLMProviderError("Failed to parse structured response from Ollama"),
            AgentDecision(reply="I can answer this myself."),
        ]
    )
    decision = await decide_with_llm(provider, registry, "what is a p value", [])
    assert decision.calls == []
    assert decision.reply == "I can answer this myself."


async def test_it_gives_up_after_the_attempt_budget(registry):
    bad = AgentDecision(calls=[ToolCall(name="sum", arguments={"a": "oops"})])
    provider = ScriptedProvider([bad, bad, bad])
    with pytest.raises(AgentDecisionError):
        await decide_with_llm(provider, registry, "add", [], max_attempts=3)
    assert len(provider.seen) == 3


async def test_the_tool_menu_reaches_the_planning_prompt(registry):
    provider = ScriptedProvider([AgentDecision(reply="done")])
    await decide_with_llm(provider, registry, "hi", [])
    system = provider.seen[0][0].content
    assert "TOOLS:" in system
    assert "sum(a: int (required), b: int)" in system
