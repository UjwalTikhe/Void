from __future__ import annotations
from abc import ABC, abstractmethod
from typing import AsyncIterator, Type, TypeVar
from pydantic import BaseModel

from app.llm.schemas import LLMRequest, LLMResponse

T = TypeVar('T', bound=BaseModel)

class BaseLLMProvider(ABC):
    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        ...
    
    @abstractmethod
    async def generate_structured(self, request: LLMRequest, schema: Type[T]) -> T:
        """Generate and parse response into a Pydantic model."""
        ...

    async def stream(self, request: LLMRequest) -> AsyncIterator[str]:
        """Yield the answer in pieces. Providers without streaming yield it whole."""
        response = await self.generate(request)
        yield response.content
