from __future__ import annotations

import asyncio
import logging
import math
import re
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.text import normalise
from app.engines.intent_parser.service import IntentParserService

from .registry import ToolRegistry
from .schemas import AgentContext, AgentDecision, Route, RouteInput, ToolCall

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class RouteMatch:
    """One tool that a rule claimed, and how strongly."""

    tool: str
    score: float
    reason: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class RouteOutcome:
    """A plan, or the reason there is none. Never an exception."""

    decision: AgentDecision | None
    reason: str
    score: float = 0.0


def _cosine(left: list[float], right: list[float]) -> float:
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)


class ToolRouter:
    """Picks the tool without asking the model.

    Rules decide whenever they are confident. Embeddings only settle a tie or
    confirm a weak rule hit, because on CPU-only hardware a model-driven choice
    costs about a minute per turn and most messages are unambiguous.
    """

    CONFIDENT = 1.0
    SIMILARITY_FLOOR = 0.25

    def __init__(
        self,
        registry: ToolRegistry,
        embedder: Embedder | None = None,
        intents: IntentParserService | None = None,
    ) -> None:
        self._registry = registry
        self._embedder = embedder
        self._intents = intents if intents is not None else IntentParserService()
        self._pattern_cache: dict[str, re.Pattern[str]] = {}
        self._desc_cache: dict[str, list[float]] = {}

    async def route(self, message: str, ctx: AgentContext) -> RouteOutcome:
        text = normalise(message)
        if not text:
            return RouteOutcome(None, "The message was empty, so nothing was routed.")

        matches = self._rule_matches(text, message, ctx)
        if not matches:
            return RouteOutcome(None, "No tool rule matched the message.")

        top = matches[0]
        tied = [match for match in matches if match.score == top.score]
        confident = top.score >= self.CONFIDENT

        # A single confident rule hit needs no embedding comparison against itself.
        if confident and len(tied) == 1:
            winner = tied[0]
            return self._checked(winner, f"rule for {winner.tool}")

        if self._embedder is None:
            if confident:
                winner = tied[0]
                return self._checked(winner, f"rule for {winner.tool}")
            return RouteOutcome(
                None, "The rules were unsure and no embedder is configured to settle it."
            )

        candidates = tied if confident else matches
        ranked = await self._most_similar(text, candidates)
        if ranked is None:
            return RouteOutcome(
                None, "The rules were unsure and the tool descriptions could not be compared."
            )

        winner, similarity = ranked
        if not confident and similarity < self.SIMILARITY_FLOOR:
            return RouteOutcome(
                None,
                f"The closest tool ({winner.tool}) scored {similarity:.2f} against the message, "
                "which is too weak to act on.",
            )
        return self._checked(winner, f"rule for {winner.tool}, similarity {similarity:.2f}")

    def _rule_matches(self, text: str, message: str, ctx: AgentContext) -> list[RouteMatch]:
        intent = None
        detected = None
        if any(route.intents for spec in self._registry.specs() for route in spec.routes):
            intent = self._intents.parse(message)
            detected = self._intents.detect_problem_type(message.lower().strip())

        matches: list[RouteMatch] = []
        data = RouteInput(text, message, ctx, intent)
        for spec in self._registry.specs():
            best: RouteMatch | None = None
            for route in spec.routes:
                fired = self._fired(route, data, detected)
                if fired is None:
                    continue
                arguments = dict(route.arguments(data)) if route.arguments else {}
                match = RouteMatch(spec.name, route.weight, f"{spec.name} {fired}", arguments)
                if best is None or match.score > best.score:
                    best = match
            if best is not None:
                matches.append(best)

        matches.sort(key=lambda match: (-match.score, match.tool))
        return matches

    def _fired(self, route: Route, data: RouteInput, detected: str | None) -> str | None:
        if route.predicate is not None and not route.predicate(data):
            return None
        for pattern in route.patterns:
            compiled = self._pattern_cache.get(pattern)
            if compiled is None:
                compiled = re.compile(pattern)
                self._pattern_cache[pattern] = compiled
            if compiled.search(data.text):
                return f"matched '{pattern}'"
        if detected is not None and detected in route.intents:
            return f"read intent {detected}"
        if route.predicate is not None and not route.patterns and not route.intents:
            return "matched its own check"
        return None

    async def _most_similar(
        self, text: str, candidates: list[RouteMatch]
    ) -> tuple[RouteMatch, float] | None:
        descriptions = []
        missing: list[str] = []
        for match in candidates:
            spec = self._registry.get(match.tool)
            desc = spec.description if spec else match.tool
            descriptions.append(desc)
            if desc not in self._desc_cache and desc not in missing:
                missing.append(desc)
        try:
            vectors = await asyncio.to_thread(self._embedder.embed, [text, *missing])
        except Exception as exc:  # a missing embedding model must not end the turn
            logger.warning("tool description embedding failed: %s", exc)
            return None
        if len(vectors) != len(missing) + 1:
            return None
        message_vector = vectors[0]
        for desc, vec in zip(missing, vectors[1:]):
            self._desc_cache[desc] = vec
        scored = [
            (match, _cosine(message_vector, self._desc_cache[desc]))
            for match, desc in zip(candidates, descriptions)
        ]
        scored.sort(key=lambda pair: (-pair[1], pair[0].tool))
        return scored[0]

    def _checked(self, match: RouteMatch, reason: str) -> RouteOutcome:
        decision = AgentDecision(calls=[ToolCall(name=match.tool, arguments=match.arguments)])
        problems = self._registry.problems_with(decision)
        if problems:
            return RouteOutcome(None, "; ".join(problems))
        return RouteOutcome(decision, f"{reason} ({match.reason})", match.score)