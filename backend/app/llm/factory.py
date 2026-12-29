from __future__ import annotations
import logging

from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.llm.base import BaseLLMProvider

# Providers are imported lazily so that a missing optional SDK (for example
# `openai` when running purely on Ollama) cannot break the whole factory.

logger = logging.getLogger(__name__)

def get_llm_provider(provider: str | None = None, api_key: str | None = None, model: str | None = None) -> BaseLLMProvider:
    provider_name = (provider or settings.LLM_PROVIDER).lower()

    if provider_name == "openai":
        try:
            from app.llm.providers.openai_provider import OpenAIProvider
            return OpenAIProvider(api_key=api_key, model=model or None)
        except ImportError as e:
            raise LLMProviderError(
                "The 'openai' package is not installed. Run: pip install openai"
            ) from e
        except LLMProviderError:
            raise

    elif provider_name == "gemini":
        try:
            from app.llm.providers.gemini_provider import GeminiProvider
            return GeminiProvider(api_key=api_key, model=model or None)
        except ImportError as e:
            raise LLMProviderError(
                "The 'google-generativeai' package is not installed. "
                "Run: pip install google-generativeai"
            ) from e
        except LLMProviderError:
            raise

    elif provider_name == "ollama":
        from app.llm.providers.ollama_provider import OllamaProvider
        return OllamaProvider(api_key=api_key, model=model or None)

    else:
        raise LLMProviderError(
            f"Unknown LLM provider: {provider_name}. "
            "Expected one of: ollama, openai, gemini."
        )
