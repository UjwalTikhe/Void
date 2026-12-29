from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.agents import (
    AgentContext,
    Route,
    RouteInput,
    ToolRegistry,
    ToolResult,
    ToolRouter,
    ToolSpec,
)
from app.core.text import normalise
from app.engines.intent_parser.service import IntentParserService


class NoArgs(BaseModel):
    pass


class ModelArgs(BaseModel):
    problem_type: str = "clustering"


class ChartArgs(BaseModel):
    request: str


async def ok_handler(args, ctx) -> ToolResult:
    return ToolResult(tool="ok", ok=True, summary="done")


def chart_arguments(data: RouteInput) -> dict:
    return {"request": data.message}


def model_arguments(data: RouteInput) -> dict:
    return {"problem_type": data.intent.problem_type if data.intent else "clustering"}


class WordEmbedder:
    """One axis per topic word, so cosine similarity is just shared vocabulary."""

    def __init__(self, axes: list[str]):
        self.axes = axes
        self.seen: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.seen.append(list(texts))
        return [[float(word in normalise(text)) for word in self.axes] for text in texts]


class BrokenEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("model file missing")


class CountingParser(IntentParserService):
    def __init__(self):
        self.calls = 0

    def parse(self, *args, **kwargs):
        self.calls += 1
        return super().parse(*args, **kwargs)


def quality_spec(routes: tuple[Route, ...]) -> ToolSpec:
    return ToolSpec(
        name="quality_report",
        description="reports data quality problems",
        arguments=NoArgs,
        handler=ok_handler,
        routes=routes,
    )


@pytest.fixture
def registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="profile_dataset",
            description="reports missing values and data quality problems in the selected dataset",
            arguments=NoArgs,
            handler=ok_handler,
            routes=(Route(patterns=(r"data quality", r"missing value")),),
        )
    )
    reg.register(
        ToolSpec(
            name="recommend_models",
            description="suggests which model fits the goal",
            arguments=ModelArgs,
            handler=ok_handler,
            routes=(
                Route(patterns=(r"which model",), arguments=model_arguments),
                Route(intents=("binary_classification", "regression"), arguments=model_arguments),
            ),
        )
    )
    reg.register(
        ToolSpec(
            name="build_chart",
            description="draws a chart of a column",
            arguments=ChartArgs,
            handler=ok_handler,
            routes=(Route(patterns=(r"chart", r"plot"), weight=2.0, arguments=chart_arguments),),
        )
    )
    return reg


@pytest.fixture
def tied_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(quality_spec((Route(patterns=(r"report",)),)))
    reg.register(
        ToolSpec(
            name="model_report",
            description="reports which model fits the goal",
            arguments=NoArgs,
            handler=ok_handler,
            routes=(Route(patterns=(r"report",)),),
        )
    )
    return reg


@pytest.fixture
def weak_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(quality_spec((Route(patterns=(r"report",), weight=0.4),)))
    return reg


@pytest.fixture
def ctx() -> AgentContext:
    return AgentContext(db=None, user_id="u1", project_id="p1", dataset_id="d1")


async def test_a_confident_rule_picks_exactly_one_tool(registry, ctx):
    outcome = await ToolRouter(registry).route("check the data quality", ctx)
    assert outcome.decision is not None
    assert [call.name for call in outcome.decision.calls] == ["profile_dataset"]
    assert outcome.score == 1.0


async def test_patterns_match_the_normalised_message(registry, ctx):
    outcome = await ToolRouter(registry).route("Check the Data_Quality!", ctx)
    assert outcome.decision.calls[0].name == "profile_dataset"


async def test_the_extractor_hands_the_tool_its_arguments(registry, ctx):
    outcome = await ToolRouter(registry).route("plot sales by region", ctx)
    call = outcome.decision.calls[0]
    assert call.name == "build_chart"
    assert call.arguments == {"request": "plot sales by region"}


async def test_a_concept_question_routes_to_nothing(registry, ctx):
    outcome = await ToolRouter(registry).route("explain what a p value means", ctx)
    assert outcome.decision is None
    assert "No tool rule matched" in outcome.reason


async def test_an_empty_message_routes_to_nothing(registry, ctx):
    outcome = await ToolRouter(registry).route("   ", ctx)
    assert outcome.decision is None


async def test_intent_alone_can_route_a_message(registry, ctx):
    outcome = await ToolRouter(registry).route("will this customer churn", ctx)
    call = outcome.decision.calls[0]
    assert call.name == "recommend_models"
    assert call.arguments == {"problem_type": "binary_classification"}
    assert "intent" in outcome.reason


async def test_the_parser_fallback_is_not_evidence(ctx):
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="cluster_rows",
            description="groups similar rows",
            arguments=NoArgs,
            handler=ok_handler,
            routes=(Route(intents=("clustering",)),),
        )
    )
    outcome = await ToolRouter(reg).route("hello there", ctx)
    assert outcome.decision is None


async def test_the_parser_is_skipped_when_no_route_uses_intents(ctx):
    parser = CountingParser()
    reg = ToolRegistry()
    reg.register(quality_spec((Route(patterns=(r"report",)),)))
    await ToolRouter(reg, intents=parser).route("give me a report", ctx)
    assert parser.calls == 0


async def test_the_heavier_rule_wins(registry, ctx):
    outcome = await ToolRouter(registry).route("chart the data quality", ctx)
    assert outcome.decision.calls[0].name == "build_chart"
    assert outcome.score == 2.0


async def test_routes_within_one_tool_do_not_stack(registry, ctx):
    outcome = await ToolRouter(registry).route("which model for churn", ctx)
    assert outcome.decision.calls[0].name == "recommend_models"
    assert outcome.score == 1.0


async def test_embeddings_settle_a_tie(tied_registry, ctx):
    embedder = WordEmbedder(["quality", "model"])
    outcome = await ToolRouter(tied_registry, embedder=embedder).route("report on the quality", ctx)
    assert outcome.decision.calls[0].name == "quality_report"
    assert embedder.seen[0][0] == "report on the quality"
    assert "reports data quality problems" in embedder.seen[0]


async def test_a_tie_without_an_embedder_is_broken_deterministically(tied_registry, ctx):
    router = ToolRouter(tied_registry)
    first = await router.route("report", ctx)
    second = await router.route("report", ctx)
    assert first.decision.calls[0].name == "model_report"
    assert second.decision.calls[0].name == "model_report"


async def test_a_weak_rule_hit_is_confirmed_by_similarity(weak_registry, ctx):
    embedder = WordEmbedder(["quality"])
    outcome = await ToolRouter(weak_registry, embedder=embedder).route("report the quality", ctx)
    assert outcome.decision.calls[0].name == "quality_report"


async def test_a_weak_rule_hit_below_the_floor_is_declined(weak_registry, ctx):
    embedder = WordEmbedder(["quality"])
    outcome = await ToolRouter(weak_registry, embedder=embedder).route("report", ctx)
    assert outcome.decision is None
    assert "too weak" in outcome.reason


async def test_a_weak_rule_hit_without_an_embedder_is_declined(weak_registry, ctx):
    outcome = await ToolRouter(weak_registry).route("report the quality", ctx)
    assert outcome.decision is None
    assert "no embedder" in outcome.reason


async def test_an_embedder_that_fails_does_not_break_the_turn(tied_registry, ctx):
    outcome = await ToolRouter(tied_registry, embedder=BrokenEmbedder()).route("report", ctx)
    assert outcome.decision is None
    assert "could not be compared" in outcome.reason


async def test_arguments_that_do_not_validate_are_declined(ctx):
    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="build_chart",
            description="draws a chart",
            arguments=ChartArgs,
            handler=ok_handler,
            routes=(Route(patterns=(r"chart",), arguments=lambda data: {}),),
        )
    )
    outcome = await ToolRouter(reg).route("chart it", ctx)
    assert outcome.decision is None
    assert "wrong arguments" in outcome.reason


async def test_the_reason_names_the_tool_and_the_rule_that_fired(registry, ctx):
    outcome = await ToolRouter(registry).route("check the data quality", ctx)
    assert "profile_dataset" in outcome.reason
    assert "data quality" in outcome.reason