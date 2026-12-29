from __future__ import annotations

import logging

from pydantic import ValidationError

from app.core.exceptions import DataMentorException

from .schemas import AgentContext, AgentDecision, ToolCall, ToolResult, ToolSpec

logger = logging.getLogger(__name__)


def _field_hint(field: object) -> str:
    annotation = getattr(field, "annotation", None)
    name = getattr(annotation, "__name__", None)
    if name:
        return name.lower()
    # `str | None` has no __name__; the planner needs "str", not "union".
    args = getattr(annotation, "__args__", ())
    parts = [getattr(arg, "__name__", "") for arg in args if arg is not type(None)]
    named = [part.lower() for part in parts if part]
    return " or ".join(named) if named else "any"


def _human_validation_error(tool: str, exc: ValidationError) -> str:
    parts = []
    for error in exc.errors():
        loc = ".".join(str(item) for item in error.get("loc") or ()) or "arguments"
        parts.append(f"{loc} {error.get('msg', 'is invalid')}")
    return f"{tool} was called with the wrong arguments: " + "; ".join(parts)


class ToolRegistry:
    """The closed list of things the assistant is allowed to do."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def specs(self) -> list[ToolSpec]:
        return list(self._tools.values())

    def menu(self) -> str:
        """The tool list as plain text, for the planning prompt and for embedding lookup."""
        blocks = []
        for spec in self.specs():
            fields = ", ".join(
                f"{name}: {_field_hint(info)}{' (required)' if info.is_required() else ''}"
                for name, info in spec.arguments.model_fields.items()
            )
            blocks.append(f"- {spec.name}({fields}) - {spec.description}")
        return "\n".join(blocks)

    def problems_with(self, decision: AgentDecision) -> list[str]:
        """Every reason the decision cannot be executed, so the model can be told and retry."""
        problems: list[str] = []
        for call in decision.calls:
            spec = self._tools.get(call.name)
            if spec is None:
                problems.append(
                    f"there is no tool called '{call.name}'; the only tools are {', '.join(self.names)}"
                )
                continue
            try:
                spec.arguments.model_validate(call.arguments)
            except ValidationError as exc:
                problems.append(_human_validation_error(call.name, exc))
        return problems

    async def run(self, call: ToolCall, ctx: AgentContext) -> ToolResult:
        """Executes one call. Never raises: a failed tool becomes a readable result."""
        spec = self._tools.get(call.name)
        if spec is None:
            return ToolResult(
                tool=call.name,
                ok=False,
                summary="",
                error=f"There is no tool called {call.name}, so nothing was run.",
            )
        try:
            args = spec.arguments.model_validate(call.arguments)
        except ValidationError as exc:
            return ToolResult(tool=call.name, ok=False, summary="", error=_human_validation_error(call.name, exc))
        try:
            return await spec.handler(args, ctx)
        except DataMentorException as exc:
            return ToolResult(tool=call.name, ok=False, summary="", error=exc.detail)
        except Exception as exc:  # a tool failing must never take the conversation down
            logger.exception("tool %s raised", call.name)
            return ToolResult(
                tool=call.name,
                ok=False,
                summary="",
                error=f"The {call.name} step failed and was skipped: {exc}",
            )
