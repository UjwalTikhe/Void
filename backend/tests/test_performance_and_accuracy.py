from __future__ import annotations

import json

import httpx
import pytest
from pydantic import BaseModel

from app.agents import AgentContext, Route, ToolRegistry, ToolResult, ToolRouter, ToolSpec
from app.engines.chat.service import _fit_prompt_budget
from app.engines.dataio import detect_text_encoding, load_dataframe
from app.llm.guardrails import SYSTEM_PROMPT_BASE
from app.llm.providers import ollama_provider
from app.llm.providers.ollama_provider import OllamaProvider
from app.llm.schemas import LLMMessage, LLMRequest
from app.rag.bm25 import BM25Index
from app.rag.embeddings import EmbeddingService
from app.rag.retriever import RAGRetriever
from app.rag.schemas import RAGChunk
from app.rag.vector_store import InMemoryVectorStore
from app.rag.verify import verify_answer


class _NoArgs(BaseModel):
    pass


async def _ok_handler(args, ctx):
    return ToolResult(tool="ok", ok=True, summary="ok")


def test_system_prompt_is_compact_and_keeps_core_rules():
    assert len(SYSTEM_PROMPT_BASE) < 3500
    assert "RESPONSE FORMAT" in SYSTEM_PROMPT_BASE
    assert "**bold**" in SYSTEM_PROMPT_BASE
    assert "150 words" in SYSTEM_PROMPT_BASE
    assert "never train models" in SYSTEM_PROMPT_BASE.lower()


def test_prompt_budget_trims_oldest_history_and_preserves_system():
    history = [
        LLMMessage(role="user", content=f"old message {i} " + ("x" * 600))
        for i in range(10)
    ]
    messages = _fit_prompt_budget("SYSTEM GUARDRAILS", history, "latest question", num_ctx=1024)
    assert messages[0].role == "system"
    assert messages[0].content == "SYSTEM GUARDRAILS"
    assert messages[-1].role == "user"
    assert messages[-1].content == "latest question"
    assert len(messages) < len(history) + 2


def test_bm25_inverted_index_matches_exact_ranking():
    docs = [
        "median imputation fills numeric missing values",
        "random forest handles outliers and skewness well",
        "MNAR missingness breaks simple mean imputation",
    ]
    idx = BM25Index(docs)
    scores = idx.scores("MNAR imputation")
    assert scores[2] > scores[0] > 0.0
    assert scores[1] == 0.0
    assert idx.ranking("MNAR imputation", top_k=2)[0][0] == 2
    assert idx.ranking("unknownwordxyz", top_k=2) == []


def test_in_memory_vector_store_uses_cached_normalized_matrix():
    store = InMemoryVectorStore()
    c1 = RAGChunk(id="c1", content="alpha", source="t")
    c2 = RAGChunk(id="c2", content="beta", source="t")
    store.add_chunks([c1, c2], [[3.0, 0.0], [0.0, 4.0]])
    hits = store.search([1.0, 0.0], top_k=1)
    assert len(hits) == 1
    assert hits[0].id == "c1"
    assert hits[0].score == pytest.approx(1.0)
    # Updating a chunk invalidates the cached matrix cleanly.
    store.add_chunks([c1], [[0.0, 1.0]])
    hits_after = store.search([0.0, 1.0], top_k=2)
    assert {h.id for h in hits_after} == {"c1", "c2"}


def test_embedding_single_cache_reuses_vectors():
    service = EmbeddingService()
    calls = 0
    original = service.embed

    def counting(texts):
        nonlocal calls
        calls += 1
        return original(texts)

    service.embed = counting  # type: ignore[method-assign]
    v1 = service.embed_single("hello world")
    v2 = service.embed_single("hello world")
    assert v1 == v2
    assert calls == 1


async def test_router_skips_embedder_for_single_confident_rule():
    class FailEmbedder:
        def embed(self, texts):
            raise AssertionError("single confident match must not call embedder")

    reg = ToolRegistry()
    reg.register(
        ToolSpec(
            name="profile_dataset",
            description="profiles dataset",
            arguments=_NoArgs,
            handler=_ok_handler,
            routes=(Route(patterns=(r"how many rows",)),),
        )
    )
    outcome = await ToolRouter(reg, embedder=FailEmbedder()).route(
        "how many rows are there", AgentContext(db=None, user_id="u1", project_id="p1")
    )
    assert outcome.decision is not None
    assert outcome.decision.calls[0].name == "profile_dataset"


async def test_retriever_embeds_query_once_across_corpus_and_dossier(tmp_path):
    dossier = tmp_path / "p1" / "d1"
    dossier.mkdir(parents=True)
    (dossier / "01_dataset_overview.md").write_text("## Overview\n500 rows, 6 columns.", encoding="utf-8")

    embedder = EmbeddingService()
    single_calls: list[str] = []
    original_single = embedder.embed_single

    def tracked_single(text: str):
        single_calls.append(text)
        return original_single(text)

    embedder.embed_single = tracked_single  # type: ignore[method-assign]
    retriever = RAGRetriever(store=InMemoryVectorStore(), embedder=embedder)
    await retriever.initialize()
    single_calls.clear()

    from app.rag import okf_dataset_compiler
    original_dir = okf_dataset_compiler.DOSSIER_ROOT
    okf_dataset_compiler.DOSSIER_ROOT = tmp_path
    try:
        import app.rag.retriever as retriever_mod
        original_fn = retriever_mod.dossier_directory
        retriever_mod.dossier_directory = lambda p, d, root=None: tmp_path / p / d
        try:
            res = await retriever.search("missing values imputation", project_id="p1", dataset_id="d1")
        finally:
            retriever_mod.dossier_directory = original_fn
    finally:
        okf_dataset_compiler.DOSSIER_ROOT = original_dir

    assert res.chunks
    assert single_calls == ["missing values imputation"]


async def test_ollama_payload_includes_keep_alive_and_num_ctx(monkeypatch):
    real_client = httpx.AsyncClient
    seen: dict = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen.update(json.loads(req.content))
        return httpx.Response(200, text=json.dumps({"message": {"content": "Hi."}, "done": True}))

    monkeypatch.setattr(
        ollama_provider.httpx,
        "AsyncClient",
        lambda *a, **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    req = LLMRequest(messages=[LLMMessage(role="user", content="hi")], max_tokens=128)
    pieces = [p async for p in OllamaProvider().stream(req)]
    assert pieces == ["Hi."]
    assert seen["keep_alive"]
    assert seen["options"]["num_ctx"] >= 2048


def test_verify_catches_r_squared_and_percent_claims():
    assert not verify_answer("The model achieved an R² of 0.87 on the test set.", "").ok
    assert not verify_answer("Balanced accuracy reached 91 percent.", "").ok
    assert verify_answer("F1 ranges from 0 to 1 and balances precision and recall.", "").ok


def test_dataio_fast_utf8_and_tsv_support(tmp_path):
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("a,b\n1,hello\n2,world\n", encoding="utf-8")
    assert detect_text_encoding(str(csv_path)) == "utf-8"
    assert len(load_dataframe(str(csv_path), "csv")) == 2

    bom_path = tmp_path / "bom.csv"
    bom_path.write_text("a,b\n1,hello\n", encoding="utf-8-sig")
    assert detect_text_encoding(str(bom_path)) == "utf-8-sig"

    tsv_path = tmp_path / "sample.tsv"
    tsv_path.write_text("a\tb\n1\tx\n2\ty\n", encoding="utf-8")
    df_tsv = load_dataframe(str(tsv_path), "tsv")
    assert list(df_tsv.columns) == ["a", "b"]
    assert len(df_tsv) == 2
