from __future__ import annotations

import json

import httpx
import pytest

from app.core.exceptions import LLMProviderError
from app.llm.base import BaseLLMProvider
from app.llm.providers import ollama_provider
from app.llm.providers.ollama_provider import OllamaProvider
from app.llm.schemas import LLMMessage, LLMRequest, LLMResponse

# Captured before any patching, so the replacement factory can build a real client.
REAL_CLIENT = httpx.AsyncClient


def serve(monkeypatch, handler) -> None:
    def factory(*args, **kwargs):
        kwargs.pop("transport", None)
        return REAL_CLIENT(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(ollama_provider.httpx, "AsyncClient", factory)


def ndjson(*objects) -> str:
    return "\n".join(json.dumps(obj) for obj in objects)


def request() -> LLMRequest:
    return LLMRequest(
        messages=[LLMMessage(role="user", content="what is imputation")],
        temperature=0.2,
        max_tokens=256,
    )


async def pieces(provider: OllamaProvider) -> list[str]:
    return [piece async for piece in provider.stream(request())]


async def test_tokens_are_yielded_as_they_arrive(monkeypatch):
    body = ndjson(
        {"message": {"content": "Imputation "}, "done": False},
        {"message": {"content": "fills gaps."}, "done": False},
        {"message": {"content": ""}, "done": True, "eval_count": 4},
    )
    seen: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(200, text=body)

    serve(monkeypatch, handler)
    assert await pieces(OllamaProvider()) == ["Imputation ", "fills gaps."]
    assert seen["stream"] is True
    assert seen["options"]["temperature"] == 0.2
    assert seen["options"]["num_predict"] == 256


async def test_blank_lines_between_objects_are_ignored(monkeypatch):
    body = ndjson({"message": {"content": "One."}}) + "\n\n" + ndjson({"done": True})
    serve(monkeypatch, lambda req: httpx.Response(200, text=body))

    assert await pieces(OllamaProvider()) == ["One."]


async def test_an_error_line_becomes_a_readable_failure(monkeypatch):
    body = ndjson({"error": "model 'llama3.2' not found, try pulling it first"})
    serve(monkeypatch, lambda req: httpx.Response(200, text=body))

    with pytest.raises(LLMProviderError) as caught:
        await pieces(OllamaProvider())
    assert "not found" in caught.value.detail


async def test_a_missing_model_names_the_pull_command(monkeypatch):
    serve(monkeypatch, lambda req: httpx.Response(404, json={"error": "not found"}))

    with pytest.raises(LLMProviderError) as caught:
        await pieces(OllamaProvider(model="llama3.2:latest"))
    assert "ollama pull llama3.2:latest" in caught.value.detail


async def test_an_unreachable_daemon_says_how_to_start_it(monkeypatch):
    def handler(req: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=req)

    serve(monkeypatch, handler)
    with pytest.raises(LLMProviderError) as caught:
        await pieces(OllamaProvider())
    assert "ollama serve" in caught.value.detail


async def test_a_stream_with_no_text_is_an_empty_response(monkeypatch):
    serve(monkeypatch, lambda req: httpx.Response(200, text=ndjson({"done": True})))

    with pytest.raises(LLMProviderError) as caught:
        await pieces(OllamaProvider())
    assert "empty response" in caught.value.detail


async def test_a_provider_without_streaming_yields_the_whole_answer():
    class WholeAnswer(BaseLLMProvider):
        async def generate(self, req):
            return LLMResponse(
                content="All at once.", model="m", provider="test"
            )

        async def generate_structured(self, req, schema):
            raise AssertionError("not used")

    assert [piece async for piece in WholeAnswer().stream(request())] == ["All at once."]