from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, Field

from app.engines.intent_parser.schemas import IntentModel


class ToolCall(BaseModel):
    """One instruction the assistant wants carried out."""

    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class ToolResult(BaseModel):
    """What a tool actually produced, worded so a reader can follow it."""

    tool: str
    ok: bool
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None


class AgentDecision(BaseModel):
    """One assistant turn: which tools to run, or the answer if nothing needs running."""

    calls: list[ToolCall] = Field(default_factory=list)
    reply: str = ""


@dataclass(frozen=True)
class AgentContext:
    """Everything a tool is allowed to see about the conversation it runs in."""

    db: Any
    user_id: str
    project_id: str
    message: str = ""
    dataset_id: str | None = None


@dataclass(frozen=True)
class RouteInput:
    """What an argument extractor is handed when its route fires."""

    text: str
    message: str
    ctx: AgentContext
    intent: IntentModel | None = None


@dataclass(frozen=True)
class Route:
    """When a message belongs to a tool, and what to hand it.

    Patterns are regular expressions written the way `normalise` leaves them, so
    "Order Date" is written "order date". Intents are IntentModel problem types.
    A predicate gates the route on engine logic that already exists; with no
    patterns or intents it is the whole test.
    """

    patterns: tuple[str, ...] = ()
    weight: float = 1.0
    intents: tuple[str, ...] = ()
    arguments: Callable[[RouteInput], dict[str, Any]] | None = None
    predicate: Callable[[RouteInput], bool] | None = None


@dataclass(frozen=True)
class ToolSpec:
    """A registered capability: what it is called, what it needs, and the code that runs it."""

    name: str
    description: str
    arguments: type[BaseModel]
    handler: Callable[[BaseModel, AgentContext], Awaitable[ToolResult]]
    routes: tuple[Route, ...] = ()
