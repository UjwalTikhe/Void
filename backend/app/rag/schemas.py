from __future__ import annotations

from pydantic import BaseModel

class RAGChunk(BaseModel):
    id: str
    content: str
    source: str  # e.g. 'algorithm_catalogue', 'archetype_corpus', 'preprocessing_guide'
    metadata: dict = {}
    score: float = 0.0

class RAGContext(BaseModel):
    chunks: list[RAGChunk] = []
    query: str = ""
    total_tokens_estimate: int = 0

class EmbeddingResult(BaseModel):
    text: str
    embedding: list[float]
    model: str
