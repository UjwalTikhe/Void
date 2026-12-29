"""The seven-stage retrieval pipeline: ingest, index, retrieve, fuse, re-rank,
compose, verify.

Stages 1-6 live here and in the modules they call; stage 7 (verify) runs on the
drafted answer, so the caller applies it after generation.
"""

from __future__ import annotations

import asyncio
import logging
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.rag.bm25 import BM25Index
from app.rag.compose import compose_context
from app.rag.embeddings import EmbeddingService
from app.rag.hybrid import hybrid_search
from app.rag.ingest import KNOWLEDGE_DIR, dossier_chunks, load_chunks
from app.rag.okf_dataset_compiler import dossier_directory
from app.rag.okf_engine import OKFFusionEngine
from app.rag.okf_schemas import OKFFusedDocument
from app.rag.rerank import DatasetSignals, rerank
from app.rag.schemas import RAGChunk, RAGContext
from app.rag.vector_store import InMemoryVectorStore, VectorStore, get_vector_store

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Retrieval:
    """What one question pulled out of the knowledge base."""

    chunks: list[RAGChunk] = field(default_factory=list)
    context: str = ""
    citations: list[str] = field(default_factory=list)
    signals: DatasetSignals = field(default_factory=DatasetSignals)
    indexed: int = 0
    candidates: int = 0

    @property
    def evidence(self) -> str:
        return "\n".join(chunk.content for chunk in self.chunks)


def _triggered_banner(violations: list[dict[str, Any]]) -> str:
    lines = ["Exception triggered by this dataset:"]
    for violation in violations:
        lines.append(
            f"- {violation['title']} ({violation['severity']}). "
            f"Why it applies: {violation['trigger_reason']}. "
            f"What to do instead: {violation['override_action']} "
            f"Source: {violation['source']}"
        )
    return "\n".join(lines) + "\n\n"


def _exception_brief(document: OKFFusedDocument) -> str:
    """The distant exception, carried alongside the rule that triggered it."""
    lines = [f"Related rule: {document.title}"]
    for exception in document.exceptions:
        citation = exception.source.display_citation() if exception.source else "Linked exception corpus"
        lines.append(
            f"- When this applies: {exception.condition}\n"
            f"  What to do instead: {exception.override_action}\n"
            f"  Source: {citation}"
        )
    return "\n".join(lines)


class RAGRetriever:
    """Hybrid retrieval with OKF fusion, so advice arrives with its exceptions.

    Indexing happens once per process and is shared by every chat turn; the
    expensive part is embedding the corpus, not answering a question.
    """

    def __init__(
        self,
        okf_bundle_dir: Path | str | None = None,
        store: VectorStore | None = None,
        embedder: EmbeddingService | None = None,
        knowledge_dir: Path | str | None = None,
    ):
        self.embedding_service = embedder or EmbeddingService()
        self.vector_store = store
        self.okf_engine = OKFFusionEngine(okf_bundle_dir)
        self.knowledge_dir = Path(knowledge_dir) if knowledge_dir else KNOWLEDGE_DIR
        self.chunks: list[RAGChunk] = []
        self._bm25: BM25Index | None = None
        self.is_initialized = False
        self._dossiers: OrderedDict[Path, tuple[str, list[RAGChunk], VectorStore, BM25Index]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def initialize(self) -> None:
        """Stages 1 and 2: ingest every source, then embed it into the index."""
        if self.is_initialized:
            return

        logger.info("Building the knowledge index.")
        self.okf_engine.load_bundle()
        okf_chunks = self.okf_engine.to_rag_chunks()

        chunks = load_chunks(
            okf_chunks=okf_chunks,
            knowledge_dir=self.knowledge_dir,
        )
        if not chunks:
            logger.warning("No knowledge chunks were found, so retrieval is unavailable.")
            return

        if self.vector_store is None:
            self.vector_store = get_vector_store()
        self.vector_store.clear()

        try:
            embeddings = await asyncio.to_thread(
                self.embedding_service.embed, [chunk.content for chunk in chunks]
            )
            await asyncio.to_thread(self.vector_store.add_chunks, chunks, embeddings)
        except Exception as exc:
            logger.error("Could not index the knowledge base: %s", exc)
            return

        self.chunks = chunks
        self._bm25 = BM25Index([chunk.content for chunk in chunks])
        self.is_initialized = True
        logger.info(
            "Indexed %d chunks (%d OKF fused documents).", len(chunks), len(okf_chunks)
        )

    async def _ensure_initialized(self) -> None:
        if self.is_initialized:
            return
        async with self._lock:
            if not self.is_initialized:
                await self.initialize()

    async def _dossier_index(
        self, directory: Path
    ) -> tuple[list[RAGChunk], VectorStore, BM25Index] | None:
        """A dataset's own dossiers, indexed apart from the shared corpus.

        Kept in memory and per directory so one project's data can never be
        retrieved into another project's chat, and so recompiling a dossier does
        not force the whole corpus to be re-embedded.
        """
        if not directory.is_dir():
            return None
        try:
            signature = "|".join(
                f"{path.name}:{path.stat().st_mtime_ns}:{path.stat().st_size}"
                for path in sorted(directory.glob("*.md"))
            )
        except OSError as exc:
            logger.error("Could not read the dataset dossier folder %s: %s", directory, exc)
            return None

        cached = self._dossiers.get(directory)
        if cached is not None and cached[0] == signature:
            self._dossiers.move_to_end(directory)
            return cached[1], cached[2], cached[3]

        chunks = dossier_chunks(directory)
        if not chunks:
            return None

        store = InMemoryVectorStore()
        try:
            embeddings = await asyncio.to_thread(
                self.embedding_service.embed, [chunk.content for chunk in chunks]
            )
            await asyncio.to_thread(store.add_chunks, chunks, embeddings)
        except Exception as exc:
            logger.error("Could not index the dataset dossier %s: %s", directory, exc)
            return None

        bm25 = BM25Index([chunk.content for chunk in chunks])
        self._dossiers[directory] = (signature, chunks, store, bm25)
        self._dossiers.move_to_end(directory)
        max_cache = max(1, int(getattr(settings, "RAG_MAX_DOSSIER_CACHE", 32)))
        while len(self._dossiers) > max_cache:
            self._dossiers.popitem(last=False)
        return chunks, store, bm25

    def _fuse(self, chunks: list[RAGChunk], context: dict[str, Any]) -> list[RAGChunk]:
        """Stage 4: attach the exceptions that belong to each retrieved rule."""
        fused: list[RAGChunk] = []
        seen_documents: set[str] = set()
        seen_violations: set[str] = set()

        for chunk in chunks:
            updated = chunk.model_copy()
            if chunk.source == "okf_fused_bundle":
                document = self.okf_engine.fused_documents.get(chunk.id)
                documents = [document] if document is not None else []
            else:
                documents = [
                    document for document in self.okf_engine.fused_for(chunk)
                    if document.id not in seen_documents
                ]

            violations: list[dict[str, Any]] = []
            for document in documents:
                seen_documents.add(document.id)
                for violation in self.okf_engine.evaluate_active_exceptions(document, context):
                    if violation["exception_id"] in seen_violations:
                        continue
                    seen_violations.add(violation["exception_id"])
                    violations.append(violation)

            metadata = dict(updated.metadata)
            if violations:
                metadata["active_violations"] = violations
                updated.content = _triggered_banner(violations) + updated.content
            elif documents and chunk.source != "okf_fused_bundle":
                briefs = [_exception_brief(document) for document in documents if document.exceptions]
                if briefs:
                    metadata["linked_okf"] = [document.id for document in documents]
                    updated.content = updated.content + "\n\n" + "\n\n".join(briefs)

            updated.metadata = metadata
            fused.append(updated)

        return fused

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        source_filter: str | None = None,
    ) -> RAGContext:
        """Stage 3 on its own: hybrid retrieval, no dataset awareness."""
        await self._ensure_initialized()
        if not self.chunks:
            return RAGContext(query=query)

        results = await hybrid_search(
            query,
            self.chunks,
            self.vector_store,
            self.embedding_service,
            top_k=top_k,
            bm25_index=self._bm25,
        )
        if source_filter:
            results = [chunk for chunk in results if chunk.source == source_filter]

        return RAGContext(
            chunks=results[:top_k],
            query=query,
            total_tokens_estimate=sum(len(chunk.content) // 4 for chunk in results[:top_k]),
        )

    async def retrieve_with_okf_exceptions(
        self,
        query: str,
        dataset_context: dict[str, Any] | None = None,
        top_k: int = 5,
    ) -> RAGContext:
        """Stages 3 and 4: retrieve, then surface the exceptions that apply."""
        context = await self.retrieve(query, top_k=top_k)
        if not dataset_context:
            return context
        context.chunks = self._fuse(context.chunks, dataset_context)
        return context

    async def search(
        self,
        query: str,
        signals: DatasetSignals | None = None,
        top_k: int | None = None,
        char_budget: int | None = None,
        *,
        project_id: str = "",
        dataset_id: str = "",
    ) -> Retrieval:
        """Stages 3 to 6 for one chat turn: retrieve, fuse, re-rank, compose."""
        await self._ensure_initialized()
        signals = signals or DatasetSignals()
        limit = top_k or settings.RAG_TOP_K
        budget = char_budget or settings.RAG_CONTEXT_CHAR_BUDGET

        if not self.chunks:
            return Retrieval(signals=signals)

        # Embed the query once and reuse across the shared corpus and dataset dossier.
        query_vector: list[float] | None = None
        if query.strip():
            try:
                query_vector = await asyncio.to_thread(self.embedding_service.embed_single, query)
            except Exception as exc:
                logger.warning("Query embedding unavailable, using lexical only: %s", exc)

        candidates = await hybrid_search(
            query,
            self.chunks,
            self.vector_store,
            self.embedding_service,
            top_k=limit * 2,
            bm25_index=self._bm25,
            query_vector=query_vector,
        )
        if project_id and dataset_id:
            dossier = await self._dossier_index(dossier_directory(project_id, dataset_id))
            if dossier is not None:
                own_chunks, own_store, own_bm25 = dossier
                candidates += await hybrid_search(
                    query,
                    own_chunks,
                    own_store,
                    self.embedding_service,
                    top_k=limit,
                    bm25_index=own_bm25,
                    query_vector=query_vector,
                )

        fused = self._fuse(candidates, signals.okf_context())
        ranked = rerank(fused, signals, query)[:limit]
        context, citations = compose_context(ranked, char_budget=budget)

        return Retrieval(
            chunks=ranked,
            context=context,
            citations=citations,
            signals=signals,
            indexed=len(self.chunks),
            candidates=len(candidates),
        )

    async def retrieve_for_analysis(
        self,
        analysis_result: dict[str, Any],
        top_k: int = 8,
    ) -> RAGContext:
        """Retrieve against a stored analysis, phrased as a question."""
        target = analysis_result.get("target_variable", "Unknown")
        problem_type = analysis_result.get("problem_type", "Unknown")
        issues = analysis_result.get("quality_issues", [])

        query_parts = [f"Predicting {target}", f"Problem type: {problem_type}"]
        if issues:
            query_parts.append(f"Data challenges: {', '.join(issues)}")

        issue_text = " ".join(issues).lower()
        dataset_context = {
            "missing_percentage": analysis_result.get("missing_percentage", 0.0),
            "duplicate_percentage": analysis_result.get("duplicate_percentage", 0.0),
            "row_count": analysis_result.get("row_count", 0),
            "column_count": analysis_result.get("column_count", 0),
            "has_high_skewness": "skew" in issue_text,
            "has_high_cardinality": "cardinality" in issue_text,
            "has_class_imbalance": "imbalan" in issue_text,
        }
        return await self.retrieve_with_okf_exceptions(
            " ".join(query_parts), dataset_context=dataset_context, top_k=top_k
        )


rag_retriever = RAGRetriever()