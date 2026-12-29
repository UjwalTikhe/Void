from __future__ import annotations

from pydantic import ValidationError

from app.core.exceptions import AgentDecisionError, LLMProviderError
from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMMessage, LLMRequest

from .registry import ToolRegistry
from .schemas import AgentDecision

DECIDE_SYSTEM = """You are the planning step of a data science assistant. You do not answer the user directly when a tool can find the answer.

Read the user's message and the context about their data, then reply with ONE JSON object and nothing else:
{"calls": [{"name": "<tool>", "arguments": {...}}], "reply": "<your answer if no tool is needed>"}

Rules:
- Only list a tool if the message genuinely needs it. Prefer one tool over many.
- If the message is a concept question you can answer from your own knowledge, leave "calls" empty and put the answer in "reply".
- Never invent a tool name, and never invent an argument that is not listed for that tool.
- Arguments must use the exact field names and types shown."""


async def decide_with_llm(
    provider: BaseLLMProvider,
    registry: ToolRegistry,
    message: str,
    history: list[LLMMessage],
    context: str = "",
    max_attempts: int = 3,
) -> AgentDecision:
    """Asks the model for a tool plan, re-asking with the validation error until it is usable.

    A small local model gets its JSON wrong often enough that one shot is not a protocol;
    feeding the exact problem back is what makes it converge.
    """
    messages = [LLMMessage(role="system", content=DECIDE_SYSTEM + "\n\nTOOLS:\n" + registry.menu())]
    messages.extend(history)
    body = message
    if context:
        body = f"{message}\n\nCONTEXT ABOUT THE USER'S DATA:\n{context}"
    messages.append(LLMMessage(role="user", content=body))

    last_problem = ""
    for _ in range(max_attempts):
        if last_problem:
            messages.append(
                LLMMessage(
                    role="user",
                    content=(
                        f"Your previous reply could not be used: {last_problem}. "
                        "Reply again with only the JSON object."
                    ),
                )
            )
        try:
            decision = await provider.generate_structured(
                LLMRequest(messages=messages, temperature=0.1, max_tokens=512), AgentDecision
            )
        except (LLMProviderError, ValidationError) as exc:
            last_problem = str(exc)
            continue
        problems = registry.problems_with(decision)
        if not problems:
            return decision
        last_problem = "; ".join(problems)

    raise AgentDecisionError(
        last_problem or "The assistant could not work out a valid plan for that message."
    )
