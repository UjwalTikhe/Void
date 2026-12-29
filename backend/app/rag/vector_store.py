"""Stage 2 - index: embeddings written to a vector store that survives restarts."""

from __future__ import annotations

import logging
import uuid
from abc import ABC, abstractmethod

import numpy as np

from app.core.config import settings
from app.rag.schemas import RAGChunk

logger = logging.getLogger(__name__)

COLLECTION_NAME = "datamentor_rag"
# A dead Qdrant must not hold up a chat turn while the client retries.
PROBE_TIMEOUT_SECONDS = 2.0


def point_id(chunk_id: str) -> str:
    """Stable id so re-indexing replaces a chunk instead of duplicating it."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"datamentor:{chunk_id}"))


class VectorStore(ABC):
    @abstractmethod
    def add_chunks(self, chunks: list[RAGChunk], embeddings: list[list[float]]) -> None:
        pass

    @abstractmethod
    def search(self, query_embedding: list[float], top_k: int = 5) -> list[RAGChunk]:
        pass

    @abstractmethod
    def clear(self) -> None:
        pass


class InMemoryVectorStore(VectorStore):
    def __init__(self):
        self.chunks: list[RAGChunk] = []
        self.embeddings: list[list[float]] = []
        self._matrix: np.ndarray | None = None

    def add_chunks(self, chunks: list[RAGChunk], embeddings: list[list[float]]) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks and embeddings must match")
        positions = {chunk.id: index for index, chunk in enumerate(self.chunks)}
        for chunk, embedding in zip(chunks, embeddings):
            index = positions.get(chunk.id)
            if index is None:
                positions[chunk.id] = len(self.chunks)
                self.chunks.append(chunk)
                self.embeddings.append(embedding)
            else:
                self.chunks[index] = chunk
                self.embeddings[index] = embedding
        self._matrix = None

    def _normalized_matrix(self) -> np.ndarray:
        if self._matrix is None:
            matrix = np.asarray(self.embeddings, dtype=np.float32)
            norms = np.linalg.norm(matrix, axis=1, keepdims=True)
            safe_norms = np.where(norms > 0, norms, 1.0)
            self._matrix = np.where(norms > 0, matrix / safe_norms, 0.0)
        return self._matrix

    def search(self, query_embedding: list[float], top_k: int = 5) -> list[RAGChunk]:
        if not self.embeddings or top_k <= 0:
            return []

        query_vec = np.asarray(query_embedding, dtype=np.float32)
        query_norm = float(np.linalg.norm(query_vec))
        if query_norm == 0.0:
            return []

        matrix = self._normalized_matrix()
        similarities = matrix @ (query_vec / query_norm)
        k = min(top_k, len(similarities))
        if k < len(similarities):
            # argpartition avoids sorting the full corpus when only top_k are needed.
            candidate_idx = np.argpartition(similarities, -k)[-k:]
            top_indices = candidate_idx[np.argsort(similarities[candidate_idx])[::-1]]
        else:
            top_indices = np.argsort(similarities)[::-1]

        results = []
        for idx in top_indices:
            score = float(similarities[idx])
            if score > 0.0:
                chunk = self.chunks[idx].model_copy()
                chunk.score = score
                results.append(chunk)

        return results

    def clear(self) -> None:
        self.chunks = []
        self.embeddings = []
        self._matrix = None


class QdrantVectorStore(VectorStore):
    def __init__(self, url: str | None = None, api_key: str | None = None):
        self.collection_name = COLLECTION_NAME
        self.client = None
        self.url = (url if url is not None else settings.QDRANT_URL or ":memory:").strip()
        try:
            from qdrant_client import QdrantClient

            if self.url in {"", ":memory:"}:
                self.client = QdrantClient(":memory:")
            else:
                kwargs = {
                    "url": self.url,
                    "timeout": PROBE_TIMEOUT_SECONDS,
                    "check_compatibility": False,
                }
                key = api_key if api_key is not None else settings.QDRANT_API_KEY
                if key:
                    kwargs["api_key"] = key
                self.client = QdrantClient(**kwargs)
        except ImportError:
            logger.warning("qdrant-client is not installed, so the vector index cannot be persisted.")
        except Exception as exc:
            logger.warning("Could not connect to Qdrant at %s: %s", self.url, exc)

    @property
    def available(self) -> bool:
        if self.client is None:
            return False
        try:
            self.client.get_collections()
            return True
        except Exception as exc:
            logger.warning("Qdrant at %s is not answering: %s", self.url, exc)
            return False

    def add_chunks(self, chunks: list[RAGChunk], embeddings: list[list[float]]) -> None:
        if not self.client:
            raise RuntimeError("QdrantClient not available")
        if not chunks:
            return

        from qdrant_client.models import Distance, PointStruct, VectorParams

        try:
            self.client.get_collection(self.collection_name)
        except Exception:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=len(embeddings[0]), distance=Distance.COSINE),
            )

        points = [
            PointStruct(id=point_id(chunk.id), vector=embedding, payload=chunk.model_dump())
            for chunk, embedding in zip(chunks, embeddings)
        ]
        self.client.upsert(collection_name=self.collection_name, points=points)

    def search(self, query_embedding: list[float], top_k: int = 5) -> list[RAGChunk]:
        if not self.client:
            raise RuntimeError("QdrantClient not available")

        try:
            response = self.client.query_points(
                collection_name=self.collection_name,
                query=query_embedding,
                limit=top_k,
                with_payload=True,
            )
            results = []
            for hit in response.points:
                chunk = RAGChunk(**(hit.payload or {}))
                chunk.score = float(hit.score)
                results.append(chunk)
            return results
        except Exception as exc:
            logger.error("Qdrant search failed: %s", exc)
            return []

    def clear(self) -> None:
        if self.client:
            try:
                self.client.delete_collection(self.collection_name)
            except Exception:
                pass


def get_vector_store(provider: str | None = None) -> VectorStore:
    """The configured store when it answers, otherwise the in-process one.

    Retrieval must keep working on a laptop with no Qdrant running, so an
    unreachable server downgrades to memory rather than failing the turn.
    """
    name = (provider or settings.VECTOR_STORE_PROVIDER).lower()
    if name == "memory":
        return InMemoryVectorStore()
    if name != "qdrant":
        raise ValueError(f"Unknown vector store provider: {name}")

    store = QdrantVectorStore()
    if store.available:
        return store
    logger.warning("Falling back to the in-memory vector index; Qdrant is not reachable.")
    return InMemoryVectorStore()