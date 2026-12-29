from __future__ import annotations
import asyncio
import json
import logging
import weakref

import httpx
from typing import AsyncIterator, Type, TypeVar
from pydantic import BaseModel

from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMRequest, LLMResponse, LLMMessage
from app.core.config import settings
from app.core.exceptions import LLMProviderError

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)

# Persistent pooled HTTP clients keyed by (event loop, AsyncClient factory).
# Keying by factory ensures test monkeypatches on httpx.AsyncClient always take effect.
_CLIENTS: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, tuple[object, httpx.AsyncClient]]" = (
    weakref.WeakKeyDictionary()
)


def _get_client() -> tuple[httpx.AsyncClient, bool]:
    """Return a reusable AsyncClient for the current loop, or a throwaway one if patched."""
    factory = httpx.AsyncClient
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return factory(), False

    # If a test replaced httpx.AsyncClient with a MockTransport wrapper, do not cache it.
    if not isinstance(factory, type) or factory is not _REAL_ASYNC_CLIENT:
        return factory(), False

    entry = _CLIENTS.get(loop)
    if entry is not None and entry[0] is factory and not entry[1].is_closed:
        return entry[1], True

    limits = httpx.Limits(max_keepalive_connections=8, max_connections=16, keepalive_expiry=60.0)
    client = factory(limits=limits)
    _CLIENTS[loop] = (factory, client)
    return client, True


_REAL_ASYNC_CLIENT = httpx.AsyncClient


class OllamaProvider(BaseLLMProvider):
    """Local LLM provider backed by Ollama.

    Requires no API key and runs fully offline, which makes it the default
    provider. Network failures surface as ``LLMProviderError`` so the chat
    service can degrade gracefully instead of returning a 500.
    """

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
    ):
        # Ollama needs no API key; the parameter exists for factory symmetry.
        self.base_url = (base_url or settings.OLLAMA_BASE_URL).rstrip('/')
        self.api_url = f"{self.base_url}/api/chat"
        self.tags_url = f"{self.base_url}/api/tags"
        self.default_model = model or settings.OLLAMA_MODEL
        self.timeout = timeout or settings.LLM_TIMEOUT_SECONDS
        self.keep_alive = getattr(settings, "OLLAMA_KEEP_ALIVE", "30m")
        self.num_ctx = getattr(settings, "OLLAMA_NUM_CTX", 4096)

    def _request_timeout(self) -> httpx.Timeout:
        return httpx.Timeout(connect=5.0, read=self.timeout, write=10.0, pool=5.0)

    async def is_available(self) -> bool:
        """Return True when Ollama is reachable.

        Lets the chat service skip a doomed generation attempt and return a
        fast, actionable message when the daemon is not running.
        """
        client, shared = _get_client()
        try:
            response = await client.get(self.tags_url, timeout=3.0)
            return response.status_code == 200
        except Exception as exc:  # network errors, timeouts, malformed URL
            logger.warning("Ollama health check failed: %s", exc)
            return False
        finally:
            if not shared:
                await client.aclose()

    async def list_models(self) -> list[str]:
        """Return locally installed model names, for diagnostics/settings UI."""
        client, shared = _get_client()
        try:
            response = await client.get(self.tags_url, timeout=5.0)
            response.raise_for_status()
            data = response.json()
            return [m.get("name", "") for m in data.get("models", [])]
        except Exception as exc:
            raise LLMProviderError(f"Failed to list Ollama models: {exc}") from exc
        finally:
            if not shared:
                await client.aclose()

    def _resolve_model(self, request: LLMRequest) -> str:
        return request.model or self.default_model

    def _payload(self, request: LLMRequest, model: str, *, stream: bool) -> dict:
        options: dict = {
            "temperature": request.temperature,
            "num_predict": request.max_tokens,
            "top_p": 0.9,
            "top_k": 40,
            "repeat_penalty": 1.1,
            "num_ctx": self.num_ctx,
        }
        if request.seed is not None:
            options["seed"] = request.seed
        payload = {
            "model": model,
            "messages": [
                {"role": msg.role, "content": msg.content} for msg in request.messages
            ],
            "stream": stream,
            "keep_alive": self.keep_alive,
            "options": options,
        }
        if request.response_format == "json_object":
            payload["format"] = "json"
        return payload

    def _failure(self, exc: Exception, model: str) -> LLMProviderError:
        """Turn a transport failure into a sentence the reader can act on."""
        if isinstance(exc, httpx.TimeoutException):
            return LLMProviderError(
                f"Ollama timed out after {self.timeout}s. The model may be too "
                "large for this machine, or still loading into memory."
            )
        if isinstance(exc, httpx.ConnectError):
            return LLMProviderError(
                f"Could not reach Ollama at {self.base_url}. Start it with "
                "'ollama serve'."
            )
        if isinstance(exc, httpx.HTTPStatusError):
            detail = ""
            if exc.response.status_code == 404:
                detail = f" Model '{model}' is not installed. Run: ollama pull {model}"
            return LLMProviderError(
                f"Ollama returned HTTP {exc.response.status_code}.{detail}"
            )
        if isinstance(exc, httpx.RequestError):
            return LLMProviderError(f"Ollama request failed: {exc}")
        return LLMProviderError(f"Ollama error: {exc}")

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = self._resolve_model(request)
        payload = self._payload(request, model, stream=False)

        client, shared = _get_client()
        try:
            response = await client.post(
                self.api_url, json=payload, timeout=self._request_timeout()
            )
            response.raise_for_status()
            data = response.json()
        except Exception as e:
            raise self._failure(e, model) from e
        finally:
            if not shared:
                await client.aclose()

        content = (data.get("message") or {}).get("content", "")
        if not content or not content.strip():
            raise LLMProviderError("Ollama returned an empty response.")

        prompt_tokens = data.get("prompt_eval_count", 0)
        completion_tokens = data.get("eval_count", 0)
        return LLMResponse(
            content=content,
            model=data.get("model", model),
            provider="ollama",
            usage={
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            },
            raw={"done_reason": data.get("done_reason")},
        )

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        """Yield tokens as Ollama produces them, one JSON object per line.

        The read timeout applies to each line rather than the whole answer, so a
        long reply on CPU-only inference is not cut off mid-sentence.
        """
        model = self._resolve_model(request)
        payload = self._payload(request, model, stream=True)
        produced = False

        client, shared = _get_client()
        try:
            async with client.stream(
                "POST", self.api_url, json=payload, timeout=self._request_timeout()
            ) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise LLMProviderError(f"Ollama error: {data['error']}")
                    piece = (data.get("message") or {}).get("content", "")
                    if piece:
                        produced = True
                        yield piece
                    if data.get("done"):
                        break
        except LLMProviderError:
            raise
        except Exception as e:
            raise self._failure(e, model) from e
        finally:
            if not shared:
                await client.aclose()

        if not produced:
            raise LLMProviderError("Ollama returned an empty response.")

    async def generate_structured(self, request: LLMRequest, schema: Type[T]) -> T:
        model = self._resolve_model(request)
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        schema_json = schema.model_json_schema()
        instruction = f"\n\nPlease respond with a JSON object that matches this schema:\n{json.dumps(schema_json)}"
        messages[-1]["content"] += instruction
        
        options: dict = {
            "temperature": request.temperature,
            "num_predict": request.max_tokens,
            "top_p": 0.9,
            "top_k": 40,
            "repeat_penalty": 1.1,
            "num_ctx": self.num_ctx,
        }
        if request.seed is not None:
            options["seed"] = request.seed
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "format": "json",
            "options": options,
        }

        client, shared = _get_client()
        try:
            response = await client.post(
                self.api_url, json=payload, timeout=self._request_timeout()
            )
            response.raise_for_status()
            data = response.json()
            content = data.get("message", {}).get("content", "")
            return schema.model_validate_json(content)
        except httpx.RequestError as e:
            raise LLMProviderError(f"Failed to connect to Ollama. Is it running? Error: {str(e)}") from e
        except Exception as e:
            raise LLMProviderError(f"Failed to parse structured response from Ollama: {str(e)}") from e
        finally:
            if not shared:
                await client.aclose()
