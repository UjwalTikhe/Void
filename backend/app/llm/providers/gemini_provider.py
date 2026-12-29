from __future__ import annotations
import json
import asyncio
from typing import Type, TypeVar
from pydantic import BaseModel
import google.generativeai as genai
from google.generativeai.types import generation_types

from app.llm.base import BaseLLMProvider
from app.llm.schemas import LLMRequest, LLMResponse, LLMMessage
from app.core.exceptions import LLMProviderError, RateLimitError
from app.core.config import settings

T = TypeVar('T', bound=BaseModel)

class GeminiProvider(BaseLLMProvider):
    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = api_key or settings.LLM_API_KEY
        if not self.api_key:
            raise LLMProviderError("No Gemini API key configured")
        genai.configure(api_key=self.api_key)
        self.default_model = model or settings.LLM_MODEL or "gemini-1.5-flash"
        self.supported_models = ["gemini-1.5-pro", "gemini-1.5-flash", "gemini-2.0-flash"]

    async def _call_with_retries(self, func, *args, **kwargs):
        max_retries = 3
        base_delay = 1.0
        
        for attempt in range(max_retries):
            try:
                # Assuming func is an async compatible generation call or running it in an executor
                # The google-generativeai package has async methods like generate_content_async
                return await func(*args, **kwargs)
            except Exception as e:
                err_str = str(e).lower()
                if "429" in err_str or "quota" in err_str or "rate limit" in err_str:
                    if attempt == max_retries - 1:
                        raise RateLimitError("Gemini rate limit exceeded after retries") from e
                    delay = base_delay * (2 ** attempt)
                    await asyncio.sleep(delay)
                else:
                    raise LLMProviderError(f"Gemini API error: {str(e)}") from e

    def _convert_messages(self, messages: list[LLMMessage]) -> list[dict]:
        gemini_messages = []
        for msg in messages:
            role = "user" if msg.role in ["user", "system"] else "model"
            gemini_messages.append({
                "role": role,
                "parts": [msg.content]
            })
        return gemini_messages

    async def generate(self, request: LLMRequest) -> LLMResponse:
        model_name = request.model if request.model in self.supported_models else self.default_model
        model = genai.GenerativeModel(model_name)
        
        contents = self._convert_messages(request.messages)
        
        generation_config = genai.GenerationConfig(
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
        )
        if request.response_format == "json_object":
            generation_config.response_mime_type = "application/json"
            
        response = await self._call_with_retries(
            model.generate_content_async,
            contents,
            generation_config=generation_config
        )
        
        usage = None
        if hasattr(response, "usage_metadata"):
            usage = {
                "prompt_tokens": response.usage_metadata.prompt_token_count,
                "completion_tokens": response.usage_metadata.candidates_token_count,
                "total_tokens": response.usage_metadata.total_token_count
            }
            
        return LLMResponse(
            content=response.text,
            model=model_name,
            provider="gemini",
            usage=usage,
            raw=response.to_dict() if hasattr(response, "to_dict") else {}
        )

    async def generate_structured(self, request: LLMRequest, schema: Type[T]) -> T:
        model_name = request.model if request.model in self.supported_models else self.default_model
        model = genai.GenerativeModel(model_name)
        
        contents = self._convert_messages(request.messages)
        
        # Append instruction for JSON format if it's not present
        schema_json = schema.model_json_schema()
        instruction = f"\n\nPlease return your response ONLY as a JSON object matching this schema:\n{json.dumps(schema_json)}"
        contents[-1]["parts"][0] += instruction
        
        generation_config = genai.GenerationConfig(
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
            response_mime_type="application/json"
        )
        
        response = await self._call_with_retries(
            model.generate_content_async,
            contents,
            generation_config=generation_config
        )
        
        try:
            return schema.model_validate_json(response.text)
        except Exception as e:
            raise LLMProviderError(f"Failed to parse structured response: {str(e)}\nRaw output: {response.text}") from e
