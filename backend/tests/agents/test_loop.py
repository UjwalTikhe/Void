from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.agents import (
    AgentContext,
    AgentDecision,
    AgentLoop,
    Route,
    ToolCall,
    ToolRegistry,
    ToolResult,
    ToolRouter,
    ToolSpec,
    looks_like_work,
)
from app.agents.loop import OBSERVATION_CHAR_LIMIT, AgentTurn
from app.core.exceptions import LLMProviderError
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMMessage, LLMRequest


class NoArgs(BaseModel):
    pass


class QueryArgs(BaseModel):
    query: str


class ScriptedProvider(BaseLLMProvider):
    def __init__(self, replies: list):
        self.replies = list(replies)
        self.seen: list[list[LLMMessage]] = []

    async def generate(self, request: LLMRequest):
        raise AssertionError("the loop must plan with generate_structured")

    async def generate_structured(self, request: LLMRequest, schema):
        self.seen.append(list(request.messages))
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


async def profile_handler(args, ctx) -> ToolResult:
    return ToolResult(
        tool="profile_dataset",
        ok=True,
        summary="4 rows and 3 columns.",
        data={"columns": [{"name": "region"}, {"name": "sales"}]},
    )


async def search_handler(args, ctx) -> ToolResult:
    return ToolResult(
        tool="web_search",
        ok=True,
        summary="one result",
        data={"results": [{"url": "https://example.com/a"}]},
    )


async def broken_handler(args, ctx) -> ToolResult:
    return ToolResult(
        tool="run_quality_check", ok=False, summary="", error="No dataset is selected."
    )


async def long_handler(args, ctx) -> ToolResult:
    return ToolResult(tool="profile_dataset", ok=True, summary="x" * 5000)


@pytest.fixture
def registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="profile_dataset",
            description="counts rows and columns",
            arguments=NoArgs,
            handler=profile_handler,
            routes=(Route(patterns=(r"how many rows",)),),
        )
    )
    reg.register(
        ToolSpec(
            name="web_search",
            description="searches the internet",
            arguments=QueryArgs,
            handler=search_handler,
            routes=(
                Route(patterns=(r"search the web",), arguments=lambda data: {"query": "pandas"}),
            ),
        )
    )
    reg.register(
        ToolSpec(
            name="run_quality_check",
            description="scores data quality",
            arguments=NoArgs,
            handler=broken_handler,
            routes=(Route(patterns=(r"quality",)),),
        )
    )
    return reg


@pytest.fixture
def ctx() -> AgentContext:
    return AgentContext(db=None, user_id="u1", project_id="p1", dataset_id="d1")


def loop(registry, provider=None) -> AgentLoop:
    return AgentLoop(registry, ToolRouter(registry), provider)


async def test_a_routed_tool_runs_and_its_result_reaches_the_prompt(registry, ctx):
    turn = await loop(registry).run("how many rows", ctx)
    assert [result.tool for result in turn.results] == ["profile_dataset"]
    assert "TOOLS RUN FOR THIS TURN" in turn.observations
    assert "4 rows and 3 columns." in turn.observations
    assert turn.citations == ["region", "sales"]
    assert turn.answer is None


async def test_conversation_does_not_wake_the_planner(registry, ctx):
    provider = ScriptedProvider([])
    turn = await loop(registry, provider).run("hello there", ctx)
    assert turn.results == []
    assert turn.observations == ""
    assert provider.seen == []


async def test_work_the_rules_missed_is_planned_by_the_model(registry, ctx):
    provider = ScriptedProvider([AgentDecision(calls=[ToolCall(name="profile_dataset")])])
    turn = await loop(registry, provider).run("tell me about my dataset", ctx)
    assert [result.tool for result in turn.results] == ["profile_dataset"]
    assert len(provider.seen) == 1
    assert turn.reason == "the model planned this turn"


async def test_a_planner_answer_is_used_without_a_second_call(registry, ctx):
    provider = ScriptedProvider([AgentDecision(reply="A p value measures surprise under a null hypothesis.")])
    turn = await loop(registry, provider).run("what is a p value in my dataset", ctx)
    assert turn.answer.startswith("A p value")
    assert turn.results == []
    assert len(provider.seen) == 1


async def test_a_planner_that_cannot_decide_does_not_break_the_turn(registry, ctx):
    provider = ScriptedProvider([LLMProviderError("ollama is not running")] * 3)
    turn = await loop(registry, provider).run("tell me about my dataset", ctx)
    assert turn.results == []
    assert turn.observations == ""
    assert turn.reason


async def test_a_failed_tool_is_reported_in_the_observations(registry, ctx):
    turn = await loop(registry).run("check the quality", ctx)
    assert "could not run" in turn.observations
    assert "No dataset is selected." in turn.observations
    assert turn.citations == []


async def test_search_performed_only_when_a_search_succeeded(registry, ctx):
    turn = await loop(registry).run("search the web for pandas", ctx)
    assert turn.search_performed is True
    assert turn.citations == ["https://example.com/a"]


async def test_the_planner_cannot_run_more_than_three_tools(registry, ctx):
    calls = [ToolCall(name="profile_dataset") for _ in range(6)]
    provider = ScriptedProvider([AgentDecision(calls=calls)])
    turn = await loop(registry, provider).run("tell me about my dataset", ctx)
    assert len(turn.results) == 3


async def test_repeated_citations_are_kept_once(registry, ctx):
    provider = ScriptedProvider(
        [AgentDecision(calls=[ToolCall(name="profile_dataset"), ToolCall(name="profile_dataset")])]
    )
    turn = await loop(registry, provider).run("tell me about my dataset", ctx)
    assert turn.citations == ["region", "sales"]


async def test_observations_are_clipped(ctx):
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="profile_dataset",
            description="counts rows and columns",
            arguments=NoArgs,
            handler=long_handler,
            routes=(Route(patterns=(r"how many rows",)),),
        )
    )
    turn = await loop(reg).run("how many rows", ctx)
    assert "truncated" in turn.observations
    assert len(turn.observations) < OBSERVATION_CHAR_LIMIT + 400


def test_looks_like_work_separates_data_questions_from_chat():
    assert looks_like_work("how good is my dataset")
    assert looks_like_work("write python code for this")
    assert not looks_like_work("thanks that helped")
    assert not looks_like_work("what is a p value")


def test_a_failed_turn_can_account_for_itself_without_a_model():
    turn = AgentTurn(results=[
        ToolResult(tool="run_sql", ok=False, summary="", error="The query names a column \"nope\"."),
        ToolResult(tool="profile_dataset", ok=True, summary="4 rows."),
    ])

    account = turn.failure_account()

    assert 'run_sql could not run: The query names a column "nope".' in account
    assert "no figures are reported" in account
    assert "profile_dataset" not in account
    assert AgentTurn().failure_account() == ""

def test_the_observations_we_emit_are_what_the_scaffolding_stripper_catches(registry):
    from app.rag.verify import strip_tool_scaffolding

    turn = loop(registry)._collect(
        [ToolResult(tool="run_sql", ok=True, summary="3 rows returned.\nContract=Two year, RowCount=250")],
        "rule",
    )

    cleaned, removed = strip_tool_scaffolding(turn.observations)

    assert removed
    assert "TOOLS RUN FOR THIS TURN" not in cleaned
    assert "ran successfully" not in cleaned
    assert "- Contract=Two year, RowCount=250" in cleaned
