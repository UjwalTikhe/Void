from __future__ import annotations
import json
import asyncio
from typing import Type, TypeVar
from pydantic import BaseModel
import openai
from openai import AsyncOpenAI
from openai import OpenAIError, RateLimitError as OpenAIRateLimitError

from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMRequest, LLMResponse, LLMMessage
from app.core.exceptions import LLMProviderError, RateLimitError
from app.core.config import settings

T = TypeVar('T', bound=BaseModel)

class OpenAIProvider(BaseLLMProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.LLM_API_KEY
        if not self.api_key:
            raise LLMProviderError("No OpenAI API key configured")
        self.client = AsyncOpenAI(api_key=self.api_key)
        self.default_model = model or settings.LLM_MODEL or "gpt-4o-mini"
        self.supported_models = ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"]

    async def _call_with_retries(self, func, *args, **kwargs):
        max_retries = 3
        base_delay = 1.0
        
        for attempt in range(max_retries):
            try:
                return await func(*args, **kwargs)
            except OpenAIRateLimitError as e:
                if attempt == max_retries - 1:
                    raise RateLimitError("OpenAI rate limit exceeded after retries") from e
                delay = base_delay * (2 ** attempt)
                await asyncio.sleep(delay)
            except OpenAIError as e:
                raise LLMProviderError(f"OpenAI API error: {str(e)}") from e
            except Exception as e:
                raise LLMProviderError(f"Unexpected error calling OpenAI: {str(e)}") from e

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model = request.model if request.model in self.supported_models else self.default_model
        
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        if request.response_format == "json_object":
            kwargs["response_format"] = {"type": "json_object"}
            
        response = await self._call_with_retries(self.client.chat.completions.create, **kwargs)
        
        content = response.choices[0].message.content or ""
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens
        } if response.usage else None
        
        return LLMResponse(
            content=content,
            model=response.model,
            provider="openai",
            usage=usage,
            raw=response.model_dump()
        )

    async def generate_structured(self, request: LLMRequest, schema: Type[T]) -> T:
        model = request.model if request.model in self.supported_models else self.default_model
        
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        kwargs = {
            "model": model,
            "messages": messages,
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        
        # We can use the parse beta method if pydantic is supported
        try:
            response = await self._call_with_retries(
                self.client.beta.chat.completions.parse,
                response_format=schema,
                **kwargs
            )
            return response.choices[0].message.parsed
        except Exception as e:
            raise LLMProviderError(f"Failed to parse structured response: {str(e)}") from e
