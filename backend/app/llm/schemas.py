from __future__ import annotations
from typing import Dict, List, Optional, Any
from pydantic import BaseModel

class LLMMessage(BaseModel):
    role: str
    content: str

class LLMRequest(BaseModel):
    messages: List[LLMMessage]
    model: Optional[str] = None
    temperature: float = 0.3
    max_tokens: int = 2048
    response_format: Optional[str] = None
    seed: Optional[int] = None

class LLMResponse(BaseModel):
    content: str
    model: str
    provider: str
    usage: Optional[Dict[str, int]] = None
    raw: Optional[Dict[str, Any]] = None

class LLMConfig(BaseModel):
    provider: str
    api_key: str
    model: str
    temperature: float = 0.3
    max_tokens: int = 2048
