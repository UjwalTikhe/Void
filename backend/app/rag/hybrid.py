"""Stage 3 - hybrid retrieval: lexical and semantic rankings fused by rank."""

from __future__ import annotations

import asyncio
import logging

from app.rag.bm25 import BM25Index
from app.rag.embeddings import EmbeddingService
from app.rag.schemas import RAGChunk
from app.rag.vector_store import VectorStore

logger = logging.getLogger(__name__)

# Reciprocal rank fusion constant. Scores from BM25 and cosine are not on the
# same scale, so they are combined by position rather than by value. Ten keeps
# rank differences sharp over a corpus of a few hundred passages; the usual 60
# flattens them until mere presence in a list outweighs a strong lexical hit.
RRF_K = 10
CANDIDATE_MULTIPLIER = 4
SEMANTIC_WEIGHT = 1.0
# With the hashing fallback the "semantic" half is lexical too, so it only
# breaks ties instead of voting equally with BM25.
FALLBACK_SEMANTIC_WEIGHT = 0.15


def reciprocal_rank_fusion(
    rankings: list[list[str]],
    weights: list[float] | None = None,
) -> dict[str, float]:
    weights = weights if weights is not None else [1.0] * len(rankings)
    fused: dict[str, float] = {}
    for ranking, weight in zip(rankings, weights):
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] = fused.get(chunk_id, 0.0) + weight / (RRF_K + rank)
    return fused


async def hybrid_search(
    query: str,
    chunks: list[RAGChunk],
    store: VectorStore,
    embedder: EmbeddingService,
    top_k: int = 6,
    *,
    bm25_index: BM25Index | None = None,
    query_vector: list[float] | None = None,
) -> list[RAGChunk]:
    """Retrieve by both wording and meaning, then fuse the two rankings.

    Either half can fail on its own - an unreachable vector database, an
    embedding model that is not installed - and the other still returns results.
    """
    if not chunks or not query.strip():
        return []

    candidates = max(top_k * CANDIDATE_MULTIPLIER, 20)
    by_id = {chunk.id: chunk for chunk in chunks}

    index = bm25_index if bm25_index is not None else BM25Index([chunk.content for chunk in chunks])
    lexical = index.ranking(query, candidates)
    lexical_ids = [chunks[idx].id for idx, _ in lexical]
    lexical_scores = {chunks[idx].id: score for idx, score in lexical}

    vector_ids: list[str] = []
    vector_scores: dict[str, float] = {}
    try:
        q_vec = (
            query_vector
            if query_vector is not None
            else await asyncio.to_thread(embedder.embed_single, query)
        )
        hits = await asyncio.to_thread(store.search, q_vec, candidates)
        for hit in hits:
            if hit.id not in by_id:
                continue
            vector_ids.append(hit.id)
            vector_scores[hit.id] = float(hit.score)
    except Exception as exc:
        logger.warning("Semantic retrieval unavailable, using lexical only: %s", exc)

    semantic_weight = SEMANTIC_WEIGHT if embedder.is_semantic else FALLBACK_SEMANTIC_WEIGHT
    fused = reciprocal_rank_fusion([lexical_ids, vector_ids], [1.0, semantic_weight])
    if not fused:
        return []

    results: list[RAGChunk] = []
    for chunk_id in sorted(fused, key=lambda key: (-fused[key], key)):
        chunk = by_id[chunk_id].model_copy()
        chunk.score = fused[chunk_id]
        chunk.metadata = {
            **chunk.metadata,
            "lexical_score": lexical_scores.get(chunk_id, 0.0),
            "vector_score": vector_scores.get(chunk_id, 0.0),
            "retrieval": "hybrid" if chunk_id in vector_scores and chunk_id in lexical_scores
            else ("lexical" if chunk_id in lexical_scores else "semantic"),
        }
        results.append(chunk)

    return results[:top_k]