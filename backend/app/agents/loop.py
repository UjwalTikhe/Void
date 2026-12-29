from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.core.exceptions import AgentDecisionError, LLMProviderError
from app.core.text import normalise
from app.engines.charts.schemas import ChartResult
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMMessage

from .protocol import decide_with_llm
from .registry import ToolRegistry
from .router import ToolRouter
from .schemas import AgentContext, ToolResult
from .tools import attachment_from_result, chart_from_result

logger = logging.getLogger(__name__)

MAX_TOOL_CALLS = 3
SUMMARY_CHAR_LIMIT = 1500
OBSERVATION_CHAR_LIMIT = 6000

_WORK_WORDS = frozenset(
    {
        "data", "dataset", "datasets", "column", "columns", "row", "rows", "table", "file",
        "csv", "excel", "model", "models", "algorithm", "algorithms", "chart", "charts",
        "graph", "plot", "code", "python", "sql", "search", "missing", "predict", "prediction",
        "analysis", "analyse", "analyze", "profile", "quality", "preprocessing", "target",
        "feature", "features", "train", "training", "outlier", "outliers", "duplicate",
    }
)


def looks_like_work(message: str) -> bool:
    """Whether a message the rules missed is worth a model call, or just conversation."""
    return bool(_WORK_WORDS.intersection(normalise(message).split()))


def _clip(text: str) -> str:
    if len(text) <= SUMMARY_CHAR_LIMIT:
        return text
    return text[:SUMMARY_CHAR_LIMIT] + " ... truncated"


def _citations_for(result: ToolResult) -> list[str]:
    data = result.data
    if result.tool == "web_search":
        return [item["url"] for item in data.get("results", []) if item.get("url")]
    if result.tool == "recommend_models":
        return [item["name"] for item in data.get("recommendations", [])]
    if result.tool == "run_quality_check":
        names: list[str] = []
        for issue in data.get("issues", []):
            names.extend(issue.get("columns", []))
        return names
    if result.tool in ("profile_dataset", "read_dataset_preview"):
        return [
            column["name"] if isinstance(column, dict) else str(column)
            for column in data.get("columns", [])
        ]
    return []


@dataclass(frozen=True)
class AgentTurn:
    """What one turn produced: real observations, or an answer the planner gave itself."""

    results: list[ToolResult] = field(default_factory=list)
    observations: str = ""
    citations: list[str] = field(default_factory=list)
    chart: ChartResult | None = None
    attachment: dict | None = None
    search_performed: bool = False
    answer: str | None = None
    reason: str = ""

    def failure_account(self) -> str:
        """The honest reply when a tool failed: what did not run, and why."""
        failed = [result for result in self.results if not result.ok]
        if not failed:
            return ""
        lines = [
            f"{result.tool} could not run: {(result.error or 'no reason was reported').strip()}"
            for result in failed
        ]
        lines.append("No results were produced, so no figures are reported for this question.")
        return "\n\n".join(lines)


class AgentLoop:
    """Decides, runs the tools, and hands back what they really produced.

    The model is asked to plan only when the rules could not decide and the
    message looks like work. Narration stays with the caller, so a turn costs at
    most one extra model call, which matters on CPU-only inference.
    """

    def __init__(
        self,
        registry: ToolRegistry,
        router: ToolRouter,
        provider: BaseLLMProvider | None = None,
    ) -> None:
        self._registry = registry
        self._router = router
        self._provider = provider

    async def run(
        self,
        message: str,
        ctx: AgentContext,
        *,
        history: list[LLMMessage] | None = None,
        context: str = "",
    ) -> AgentTurn:
        outcome = await self._router.route(message, ctx)
        decision = outcome.decision
        reason = outcome.reason

        if decision is None and self._provider is not None and looks_like_work(message):
            try:
                decision = await decide_with_llm(
                    self._provider, self._registry, message, history or [], context=context
                )
                reason = "the model planned this turn"
            except (AgentDecisionError, LLMProviderError) as exc:
                logger.info("Tool planning produced nothing usable: %s", exc)
                reason = getattr(exc, "detail", str(exc))

        if decision is None:
            return AgentTurn(reason=reason)
        if not decision.calls:
            return AgentTurn(answer=decision.reply.strip() or None, reason=reason)

        results = [
            await self._registry.run(call, ctx) for call in decision.calls[:MAX_TOOL_CALLS]
        ]
        return self._collect(results, reason)

    def _collect(self, results: list[ToolResult], reason: str) -> AgentTurn:
        blocks: list[str] = []
        citations: list[str] = []
        chart: ChartResult | None = None
        attachment: dict | None = None
        for result in results:
            if result.ok:
                blocks.append(f"{result.tool} ran successfully:\n{_clip(result.summary)}")
                citations.extend(_citations_for(result))
                if result.tool == "build_chart":
                    chart = chart_from_result(result) or chart
                if result.tool == "export_table":
                    attachment = attachment_from_result(result) or attachment
            else:
                blocks.append(f"{result.tool} could not run:\n{_clip(result.error or '')}")

        observations = ""
        if blocks:
            body = "\n\n".join(blocks)[:OBSERVATION_CHAR_LIMIT]
            observations = (
                "\n\nTOOLS RUN FOR THIS TURN (real results, not guesses):\n"
                f"{body}\n"
                "Answer using only the figures above. If a tool failed, say plainly what is "
                "missing and what the user can do next. Never invent a number that is not "
                "above, and never report model performance metrics, because no model was trained."
            )

        return AgentTurn(
            results=results,
            observations=observations,
            citations=list(dict.fromkeys(citations)),
            chart=chart,
            attachment=attachment,
            search_performed=any(r.tool == "web_search" and r.ok for r in results),
            reason=reason,
        )