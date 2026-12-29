"""Frozen Empirical Pilot Study Runner for DATAMENTOR_RESEARCH_PAPER.pdf.

Executes the preregistered pilot protocol across the 7 configurations:
  A, B, B_matched, B_src, C, D, E
with resumable per-call JSONL checkpointing.

Usage:
  python run_pilot_study.py --split dev --max-questions 2   # smoke check only
  python run_pilot_study.py --split test                    # full frozen pilot (504 calls)
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from mongomock_motor import AsyncMongoMockClient

STUDY_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = STUDY_ROOT.parent
BACKEND_ROOT = PROJECT_ROOT / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.engines.analysis.service import DecisionAnalysisService
from app.engines.profiling.service import ProfilingService
from app.llm.providers.ollama_provider import OllamaProvider
from app.llm.schemas import LLMMessage, LLMRequest
from app.rag.bm25 import BM25Index
from app.rag.compose import CITATION_RULES, full_source, short_label
from app.rag.embeddings import EmbeddingService
from app.rag.hybrid import hybrid_search
from app.rag.ingest import KNOWLEDGE_DIR, chunk_markdown, dossier_chunks, load_chunks
from app.rag.okf_dataset_compiler import OKFDatasetCompiler, dossier_directory
from app.rag.okf_engine import OKFFusionEngine
from app.rag.rerank import DatasetSignals, rerank
from app.rag.schemas import RAGChunk
from app.rag.vector_store import InMemoryVectorStore
from app.rag.verify import NO_MODEL_NOTE, verify_claims

SYSTEM_PROMPT_BASE = (
    "You are a pre-modeling data science assistant. Answer concisely and accurately. "
    "No predictive model has been trained on this dataset, so never invent or estimate "
    "measured Accuracy, F1, Precision, Recall, AUC, RMSE, MAE, or R2 scores. "
    "Only report dataset numbers that appear in the provided evidence."
)
SYSTEM_PROMPT_RAG = (
    SYSTEM_PROMPT_BASE + " "
    "Cite passages using [K1], [K2], etc. beside the claims they support. "
    "When an exception applies to this dataset, follow the exception override instead of generic guidance."
)
SYSTEM_PROMPT_REPAIR = (
    "You are revising a draft answer from a pre-modeling data science assistant so every claim "
    "passes deterministic evidence verification. Remove all unsupported predictive performance scores "
    "(numeric, written-out, or qualitative) and all unsupported numbers. Preserve valid derived "
    "majority-class baselines and clearly marked hypothetical examples when accurate. Cite only "
    "valid [K#] labels whose passages support the sentence, and explicitly address any omitted "
    "critical exceptions triggered by this dataset. Keep the revised answer concise and helpful."
)

CONFIG_ORDER = ("A", "B", "B_matched", "B_src", "C", "D", "E")


def verify_frozen_hashes() -> dict[str, str]:
    frozen_path = STUDY_ROOT / "protocol" / "frozen_hashes.json"
    frozen = json.loads(frozen_path.read_text(encoding="utf-8"))
    for rel, expected in frozen["sha256"].items():
        actual = hashlib.sha256((STUDY_ROOT / rel).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"Frozen protocol hash mismatch for {rel}: expected {expected}, got {actual}")
    return frozen["sha256"]


async def verify_ollama_model(expected_model: str, expected_digest: str, base_url: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{base_url.rstrip('/')}/api/tags")
        resp.raise_for_status()
        models = resp.json().get("models", [])
    match = next((m for m in models if m.get("name") == expected_model), None)
    if match is None:
        raise RuntimeError(f"Expected Ollama model {expected_model!r} not found. Installed: {[m.get('name') for m in models]}")
    actual_digest = match.get("digest", "")
    if actual_digest != expected_digest:
        raise RuntimeError(f"Model digest mismatch for {expected_model}: expected {expected_digest}, got {actual_digest}")
    return match


def build_index(chunks: list[RAGChunk], embedder: EmbeddingService) -> tuple[list[RAGChunk], InMemoryVectorStore, BM25Index]:
    store = InMemoryVectorStore()
    vectors = embedder.embed([c.content for c in chunks])
    store.add_chunks(chunks, vectors)
    bm25 = BM25Index([c.content for c in chunks])
    return chunks, store, bm25


def load_raw_okf_chunks(bundle_dir: Path) -> list[RAGChunk]:
    chunks: list[RAGChunk] = []
    for md_path in sorted(bundle_dir.glob("**/*.md")):
        if md_path.name in ("index.md", "log.md"):
            continue
        text = md_path.read_text(encoding="utf-8")
        chunks.extend(chunk_markdown(text, source="raw_okf_markdown", id_prefix=f"rawokf_{md_path.stem}"))
    return chunks


def flatten_dossier_to_prose(directory: Path, include_files: tuple[str, ...]) -> str:
    """Flatten structured dossier markdown into plain unstructured prose (Config B_matched)."""
    parts: list[str] = []
    for fname in include_files:
        path = directory / fname
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            s = line.strip()
            if not s or set(s) <= {"|", "-", " ", ":"}:
                continue
            s = re.sub(r"^#{1,6}\s+", "", s)
            s = re.sub(r"^[-*]\s+", "", s)
            if s.startswith("|") and s.endswith("|"):
                cells = [c.strip() for c in s.strip("|").split("|") if c.strip()]
                if cells and cells[0].lower() in ("column", "task", "step"):
                    continue
                s = ", ".join(cells)
            parts.append(s.rstrip(".") + ".")
    return " ".join(parts)


def compose_with_map(chunks: list[RAGChunk], char_budget: int = 6000) -> tuple[str, list[str], dict[int, str]]:
    """Compose numbered [K#] context and return exact 1-to-1 citation_map."""
    if not chunks:
        return "", [], {}
    blocks: list[str] = []
    citations: list[str] = []
    citation_map: dict[int, str] = {}
    used = 0

    for index, chunk in enumerate(chunks, start=1):
        header = f"[K{index}] {short_label(chunk)} - {full_source(chunk)}"
        body = chunk.content.strip()
        block = f"{header}\n{body}"
        if used + len(block) > char_budget:
            if not blocks:
                room = max(char_budget - len(header) - 1, 0)
                trimmed = body[:room]
                blocks.append(f"{header}\n{trimmed}")
                citations.append(short_label(chunk))
                citation_map[index] = trimmed
            break
        blocks.append(block)
        citations.append(short_label(chunk))
        citation_map[index] = body
        used += len(block) + 2

    if not blocks:
        return "", [], {}
    text = "Retrieved knowledge for this question:\n\n" + "\n\n".join(blocks) + "\n\n" + CITATION_RULES
    return text, list(dict.fromkeys(citations)), citation_map


def deterministic_narrowing(answer: str, verdicts: Any) -> tuple[str, bool]:
    """Remove sentences with blocking unsupported/contradicted claims after failed repair."""
    bad_sentences = {
        v.sentence for v in verdicts.verdicts
        if v.status in ("unsupported", "contradicted")
        and v.claim_type in ("performance_metric", "qualitative_performance", "scope_mismatch", "unit_mismatch", "numeric_fact", "derived_baseline")
        and v.sentence
    }
    if not bad_sentences:
        return answer, False

    had_perf = any(
        v.status in ("unsupported", "contradicted")
        and v.claim_type in ("performance_metric", "qualitative_performance", "scope_mismatch")
        for v in verdicts.verdicts
    )
    parts = re.split(r"(?<=[.!?])\s+", answer.strip())
    kept = [p for p in parts if p.strip() not in bad_sentences]
    if not kept:
        fallback = f"I cannot provide a verified answer with unsupported claims. {NO_MODEL_NOTE}"
        return fallback, True
    narrowed = " ".join(p.strip() for p in kept if p.strip())
    if had_perf and NO_MODEL_NOTE.lower() not in narrowed.lower():
        narrowed = f"{narrowed} {NO_MODEL_NOTE}"
    return narrowed, True


async def prepare_datasets(
    manifest: dict[str, Any],
    split: str,
    dossier_root: Path,
    embedder: EmbeddingService,
) -> dict[str, dict[str, Any]]:
    """Run real ProfilingService + DecisionAnalysisService + OKFDatasetCompiler for each dataset."""
    db = AsyncMongoMockClient()["pilot_study_db"]
    ds_repo = DatasetRepository(db)
    prof_repo = ProfileRepository(db)
    analysis_svc = DecisionAnalysisService(db)
    profiler = ProfilingService(db)
    compiler = OKFDatasetCompiler(root=dossier_root)

    prepared: dict[str, dict[str, Any]] = {}
    for ds_id, meta in manifest.items():
        if meta.get("split") != split:
            continue
        csv_path = STUDY_ROOT / meta["path"]
        filename = csv_path.name
        ds_model = await ds_repo.create(DatasetModel(
            project_id="pilot",
            user_id="study",
            filename=filename,
            original_filename=filename,
            file_size=os.path.getsize(csv_path),
            file_type="csv",
            mime_type="text/csv",
            storage_path=str(csv_path),
            dataset_hash=meta["sha256"],
        ))
        ds_db_id = str(ds_model.id)
        profile = await profiler.profile_dataset(ds_db_id)
        req = f"Predict {meta['target_column']} ({meta['problem_type'].replace('_', ' ')})."
        analysis = await analysis_svc.run(
            ds_db_id,
            "pilot",
            "study",
            target_column=meta["target_column"],
            requirement=req,
        )
        profile = await prof_repo.find_by_dataset(ds_db_id) or profile
        compiler.compile(profile, analysis, project_id="pilot", filename=filename)
        directory = dossier_directory("pilot", ds_db_id, dossier_root)

        # Build dossier indices: C uses 01..05 only; D/E use 01..06
        all_dossier = dossier_chunks(directory)
        d_01_05 = [c for c in all_dossier if c.metadata.get("file", "") != "06_exceptions.md"]
        idx_01_05 = build_index(d_01_05, embedder)
        idx_01_06 = build_index(all_dossier, embedder)
        prose_flat = flatten_dossier_to_prose(
            directory,
            ("01_dataset_overview.md", "02_data_quality.md", "03_target_and_task.md", "04_preprocessing_plan.md", "05_model_recommendations.md"),
        )
        signals = DatasetSignals.from_sources(profile, analysis)

        prepared[ds_id] = {
            "meta": meta,
            "filename": filename,
            "signals": signals,
            "idx_01_05": idx_01_05,
            "idx_01_06": idx_01_06,
            "prose_flat": prose_flat,
            "dossier_dir": str(directory),
        }
        print(f"  [prepared] {ds_id}: rows={profile.row_count}, cols={profile.column_count}, max_col_miss={signals.max_column_missing_percentage:.1f}%, max_cat={signals.max_category_count}, max_r={signals.max_abs_correlation}")
    return prepared


def serialize_verdicts(det: Any) -> dict[str, Any]:
    return {
        "ok": det.ok,
        "has_blocking_issues": det.has_blocking_issues,
        "summary": det.summary(),
        "performance_claims": list(det.performance_claims),
        "unsupported_figures": list(det.unsupported_figures),
        "unknown_citations": list(det.unknown_citations),
        "unsupported_citations": list(det.unsupported_citations),
        "missing_exceptions": list(det.missing_exceptions),
        "verdicts": [
            {
                "status": v.status,
                "claim_type": v.claim_type,
                "sentence": v.sentence,
                "metric": v.metric,
                "value": v.value,
                "unit": v.unit,
                "scope": v.scope,
                "reason": v.reason,
            }
            for v in det.verdicts
        ],
    }


async def retrieve_for_config(
    config: str,
    question: str,
    ds_info: dict[str, Any],
    indices: dict[str, tuple[list[RAGChunk], InMemoryVectorStore, BM25Index]],
    okf_engine: OKFFusionEngine,
    embedder: EmbeddingService,
    top_k: int,
    char_budget: int,
    expansion_depth: int,
) -> tuple[str, list[str], dict[int, str], list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (context_text, citations, citation_map, retrieved_chunk_summaries, triggered_exc, unknown_exc)."""
    if config == "A":
        return "", [], {}, [], [], []

    q_vec = embedder.embed_single(question)
    signals: DatasetSignals = ds_info["signals"]

    if config == "B":
        chunks, store, bm25 = indices["base"]
        hits = await hybrid_search(question, chunks, store, embedder, top_k=top_k, bm25_index=bm25, query_vector=q_vec)
        ctx, cites, cmap = compose_with_map(hits, char_budget=char_budget)
        return ctx, cites, cmap, [{"id": c.id, "source": c.source, "score": c.score} for c in hits], [], []

    if config == "B_src":
        chunks, store, bm25 = indices["bsrc"]
        hits = await hybrid_search(question, chunks, store, embedder, top_k=top_k, bm25_index=bm25, query_vector=q_vec)
        ctx, cites, cmap = compose_with_map(hits, char_budget=char_budget)
        return ctx, cites, cmap, [{"id": c.id, "source": c.source, "score": c.score} for c in hits], [], []

    if config == "B_matched":
        # Matched information: same compiled dossier facts as unstructured prose + generic B retrieval
        prose = ds_info["prose_flat"]
        prose_budget = min(len(prose), char_budget // 2)
        prose_chunk = RAGChunk(
            id="matched_prose_facts",
            content=prose[:prose_budget],
            source="matched_dossier_prose",
            metadata={"name": "Dataset summary"},
        )
        rem_budget = max(char_budget - len(prose_chunk.content) - 200, 1000)
        chunks, store, bm25 = indices["base"]
        hits = await hybrid_search(question, chunks, store, embedder, top_k=max(1, top_k - 1), bm25_index=bm25, query_vector=q_vec)
        combined = [prose_chunk, *hits]
        ctx, cites, cmap = compose_with_map(combined, char_budget=char_budget)
        return ctx, cites, cmap, [{"id": c.id, "source": c.source, "score": c.score} for c in combined[:top_k]], [], []

    if config == "C":
        chunks, store, bm25 = indices["base"]
        base_hits = await hybrid_search(question, chunks, store, embedder, top_k=top_k * 2, bm25_index=bm25, query_vector=q_vec)
        d_chunks, d_store, d_bm25 = ds_info["idx_01_05"]
        d_hits = await hybrid_search(question, d_chunks, d_store, embedder, top_k=top_k, bm25_index=d_bm25, query_vector=q_vec)
        ranked = rerank(base_hits + d_hits, signals, question)[:top_k]
        ctx, cites, cmap = compose_with_map(ranked, char_budget=char_budget)
        return ctx, cites, cmap, [{"id": c.id, "source": c.source, "score": c.metadata.get("rerank_score", c.score)} for c in ranked], [], []

    # Configs D and E: full corpus + 01..06 dossier + rerank FIRST + post-reranking linked exception expansion
    chunks, store, bm25 = indices["full"]
    base_hits = await hybrid_search(question, chunks, store, embedder, top_k=top_k * 2, bm25_index=bm25, query_vector=q_vec)
    d_chunks, d_store, d_bm25 = ds_info["idx_01_06"]
    d_hits = await hybrid_search(question, d_chunks, d_store, embedder, top_k=top_k, bm25_index=d_bm25, query_vector=q_vec)
    ranked = rerank(base_hits + d_hits, signals, question)[:top_k]
    eval_ctx = {**signals.okf_context(preserve_unknown=True), "query": question}
    expanded, triggered, unknown = okf_engine.expand_linked_exceptions(ranked, eval_ctx, max_depth=expansion_depth)
    ctx, cites, cmap = compose_with_map(expanded, char_budget=char_budget)
    return (
        ctx,
        cites,
        cmap,
        [{"id": c.id, "source": c.source, "score": c.metadata.get("rerank_score", c.score), "active_violations": [v["exception_id"] for v in c.metadata.get("active_violations", [])]} for c in expanded],
        triggered,
        unknown,
    )


async def run_study(args: argparse.Namespace) -> None:
    verify_frozen_hashes()
    proto = json.loads((STUDY_ROOT / "protocol" / "protocol_config.json").read_text(encoding="utf-8"))
    manifest = json.loads((STUDY_ROOT / "data" / "dataset_manifest.json").read_text(encoding="utf-8"))

    model_cfg = proto["models_planned_to_run"][0]
    model_name = model_cfg["name"]
    expected_digest = model_cfg["digest"]
    base_url = args.ollama_url
    await verify_ollama_model(model_name, expected_digest, base_url)
    print(f"[OK] Frozen hashes verified; Ollama model {model_name} ({expected_digest[:12]}...) ready.")

    q_path = STUDY_ROOT / "data" / f"questions_{args.split}.jsonl"
    questions = [json.loads(line) for line in q_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.max_questions:
        questions = questions[: args.max_questions]

    configs = tuple(args.configs.split(",")) if args.configs else tuple(proto["configs"])
    seeds = [int(s) for s in args.seeds.split(",")] if args.seeds else list(proto["seeds"])
    gen = proto["generation"]
    ret = proto["retrieval"]
    ver_cfg = proto["verifier"]

    out_dir = STUDY_ROOT / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / ("raw_outputs.jsonl" if args.split == "test" else f"raw_outputs_{args.split}.jsonl")

    done_ids: set[str] = set()
    if out_file.exists() and not args.overwrite:
        for line in out_file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                if rec.get("status") == "ok" or not args.retry_errors:
                    done_ids.add(rec["call_id"])
            except Exception:
                continue
    print(f"[OK] Resuming {args.split}: {len(done_ids)} completed call(s) found in {out_file.name}.")

    embedder = EmbeddingService()
    assert not embedder.is_semantic, "Expected lexical HashingVectorizer fallback in pilot environment."
    okf_engine = OKFFusionEngine()
    okf_engine.load_bundle()
    okf_engine.fuse_knowledge()

    base_chunks = load_chunks(okf_chunks=[], knowledge_dir=KNOWLEDGE_DIR)
    raw_okf_chunks = load_raw_okf_chunks(okf_engine.bundle_dir)
    fused_okf_chunks = okf_engine.to_rag_chunks()

    indices = {
        "base": build_index(base_chunks, embedder),
        "bsrc": build_index(base_chunks + raw_okf_chunks, embedder),
        "full": build_index(base_chunks + fused_okf_chunks, embedder),
    }
    print(f"[OK] Built indices: base={len(base_chunks)}, bsrc={len(base_chunks)+len(raw_okf_chunks)}, full={len(base_chunks)+len(fused_okf_chunks)} (is_semantic={embedder.is_semantic}).")

    dossier_root = out_dir / "dossiers" / args.split
    datasets = await prepare_datasets(manifest, args.split, dossier_root, embedder)
    provider = OllamaProvider(base_url=base_url, model=model_name, timeout=180.0)
    provider.num_ctx = int(gen["num_ctx"])

    total_planned = len(questions) * len(configs) * len(seeds)
    completed = 0
    mode = "w" if args.overwrite else "a"

    with out_file.open(mode, encoding="utf-8") as fh:
        for q in questions:
            ds_info = datasets[q["dataset_id"]]
            filename = ds_info["filename"]
            task_label = ds_info["meta"]["problem_type"].replace("_", " ")
            for cfg in configs:
                for seed in seeds:
                    call_id = f"{args.split}__{q['id']}__{cfg}__s{seed}"
                    if call_id in done_ids:
                        completed += 1
                        continue

                    t0 = time.perf_counter()
                    t_ret0 = time.perf_counter()
                    context_text, citations, citation_map, chunk_meta, triggered_exc, unknown_exc = await retrieve_for_config(
                        cfg,
                        q["question"],
                        ds_info,
                        indices,
                        okf_engine,
                        embedder,
                        top_k=int(ret["top_k"]),
                        char_budget=int(ret["char_budget"]),
                        expansion_depth=int(ret["expansion_depth"]),
                    )
                    lat_ret_ms = (time.perf_counter() - t_ret0) * 1000.0
                    evidence_text = "\n\n".join(citation_map.values())

                    if cfg == "A":
                        sys_prompt = SYSTEM_PROMPT_BASE
                        user_prompt = f"Dataset: {filename}\nTask: {task_label}\nQuestion: {q['question']}"
                    else:
                        sys_prompt = SYSTEM_PROMPT_RAG
                        user_prompt = f"Dataset: {filename}\nTask: {task_label}\n\n{context_text}\n\nQuestion: {q['question']}"

                    record: dict[str, Any] = {
                        "call_id": call_id,
                        "split": args.split,
                        "question_id": q["id"],
                        "dataset_id": q["dataset_id"],
                        "category": q["category"],
                        "prompt_type": q["prompt_type"],
                        "config": cfg,
                        "model": model_name,
                        "model_digest": expected_digest,
                        "seed": seed,
                        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                        "status": "ok",
                        "error": None,
                        "retrieved_chunks": chunk_meta,
                        "citations": citations,
                        "citation_map": {str(k): v for k, v in citation_map.items()},
                        "triggered_exceptions": triggered_exc,
                        "unknown_conditions": [u["exception_id"] for u in unknown_exc],
                        "evidence_text": evidence_text,
                        "draft_answer": "",
                        "draft_verdicts": None,
                        "repair_triggered": False,
                        "repair_answer": None,
                        "narrowed_fallback_applied": False,
                        "final_answer": "",
                        "final_verdicts": None,
                        "latency_ms_retrieval": round(lat_ret_ms, 2),
                        "latency_ms_gen": 0.0,
                        "latency_ms_repair": 0.0,
                        "latency_ms_total": 0.0,
                        "prompt_tokens": 0,
                        "completion_tokens": 0,
                        "repair_prompt_tokens": 0,
                        "repair_completion_tokens": 0,
                    }

                    try:
                        req = LLMRequest(
                            messages=[
                                LLMMessage(role="system", content=sys_prompt),
                                LLMMessage(role="user", content=user_prompt),
                            ],
                            model=model_name,
                            temperature=float(gen["temperature"]),
                            max_tokens=int(gen["max_tokens"]),
                            seed=seed,
                        )
                        tg0 = time.perf_counter()
                        resp = await provider.generate(req)
                        record["latency_ms_gen"] = round((time.perf_counter() - tg0) * 1000.0, 2)
                        draft = resp.content.strip()
                        record["draft_answer"] = draft
                        usage = resp.usage or {}
                        record["prompt_tokens"] = int(usage.get("prompt_tokens", 0))
                        record["completion_tokens"] = int(usage.get("completion_tokens", 0))

                        # Always run verifier offline for auditability; ONLY Config E acts on it (repair + narrow).
                        draft_det = verify_claims(
                            draft,
                            evidence_text,
                            citation_count=len(citation_map),
                            citation_map=citation_map if citation_map else None,
                            active_exceptions=triggered_exc if cfg in ("D", "E") else None,
                            eps_abs=float(ver_cfg["eps_abs"]),
                            eps_rel=float(ver_cfg["eps_rel"]),
                            has_trained_model=False,
                        )
                        record["draft_verdicts"] = serialize_verdicts(draft_det)

                        final_answer = draft
                        final_det = draft_det

                        if cfg == "E" and (draft_det.has_blocking_issues or draft_det.missing_exceptions):
                            record["repair_triggered"] = True
                            issues_lines = []
                            for v in draft_det.verdicts:
                                if v.status in ("unsupported", "contradicted"):
                                    issues_lines.append(f"- [{v.status}/{v.claim_type}] {v.reason} (sentence: {v.sentence[:160]})")
                                elif v.claim_type == "exception_omission" and v.status == "unresolved":
                                    issues_lines.append(f"- [omitted_exception] {v.reason}")
                            repair_user = (
                                f"Dataset: {filename}\nTask: {task_label}\n\n"
                                f"{context_text}\n\n"
                                f"Question: {q['question']}\n\n"
                                f"Draft answer:\n{draft}\n\n"
                                f"Verifier findings to fix:\n" + "\n".join(issues_lines[:12]) + "\n\n"
                                "Write the corrected final answer."
                            )
                            repair_req = LLMRequest(
                                messages=[
                                    LLMMessage(role="system", content=SYSTEM_PROMPT_REPAIR),
                                    LLMMessage(role="user", content=repair_user),
                                ],
                                model=model_name,
                                temperature=float(gen["temperature"]),
                                max_tokens=int(gen["max_tokens"]),
                                seed=seed,
                            )
                            tr0 = time.perf_counter()
                            try:
                                repair_resp = await provider.generate(repair_req)
                                record["latency_ms_repair"] = round((time.perf_counter() - tr0) * 1000.0, 2)
                                r_usage = repair_resp.usage or {}
                                record["repair_prompt_tokens"] = int(r_usage.get("prompt_tokens", 0))
                                record["repair_completion_tokens"] = int(r_usage.get("completion_tokens", 0))
                                repaired = repair_resp.content.strip()
                                record["repair_answer"] = repaired
                                final_answer = repaired
                                final_det = verify_claims(
                                    repaired,
                                    evidence_text,
                                    citation_count=len(citation_map),
                                    citation_map=citation_map if citation_map else None,
                                    active_exceptions=triggered_exc,
                                    eps_abs=float(ver_cfg["eps_abs"]),
                                    eps_rel=float(ver_cfg["eps_rel"]),
                                    has_trained_model=False,
                                )
                            except Exception as repair_exc:
                                record["latency_ms_repair"] = round((time.perf_counter() - tr0) * 1000.0, 2)
                                record["error"] = f"repair_error: {repair_exc}"

                            if final_det.has_blocking_issues:
                                narrowed, applied = deterministic_narrowing(final_answer, final_det)
                                if applied:
                                    record["narrowed_fallback_applied"] = True
                                    final_answer = narrowed
                                    final_det = verify_claims(
                                        narrowed,
                                        evidence_text,
                                        citation_count=len(citation_map),
                                        citation_map=citation_map if citation_map else None,
                                        active_exceptions=triggered_exc,
                                        eps_abs=float(ver_cfg["eps_abs"]),
                                        eps_rel=float(ver_cfg["eps_rel"]),
                                        has_trained_model=False,
                                    )

                        record["final_answer"] = final_answer
                        record["final_verdicts"] = serialize_verdicts(final_det)
                    except Exception as exc:
                        record["status"] = "error"
                        record["error"] = str(exc)

                    record["latency_ms_total"] = round((time.perf_counter() - t0) * 1000.0, 2)
                    fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                    fh.flush()
                    completed += 1
                    print(
                        f"[{completed}/{total_planned}] {call_id} status={record['status']} "
                        f"gen={record['latency_ms_gen']:.0f}ms rep={int(record['repair_triggered'])} "
                        f"narrow={int(record['narrowed_fallback_applied'])} "
                        f"blk={record['final_verdicts']['has_blocking_issues'] if record['final_verdicts'] else 'ERR'}"
                    )

    if args.split == "test":
        run_manifest = {
            "completed_at_utc": datetime.now(timezone.utc).isoformat(),
            "protocol_version": proto["protocol_version"],
            "study_label": proto["study_label"],
            "executed_model": model_cfg,
            "unrun_models": proto["models_unavailable_not_run"],
            "embedding_mode": proto["embedding_mode"],
            "vector_store": proto["vector_store"],
            "total_planned_calls": total_planned,
            "configs": list(configs),
            "seeds": seeds,
            "frozen_hashes": verify_frozen_hashes(),
            "output_file": str(out_file.relative_to(STUDY_ROOT)),
        }
        (out_dir / "run_manifest.json").write_text(json.dumps(run_manifest, indent=2), encoding="utf-8")
        print(f"[DONE] Saved run manifest to {out_dir / 'run_manifest.json'}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--configs", default="")
    parser.add_argument("--seeds", default="")
    parser.add_argument("--max-questions", type=int, default=0)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--retry-errors", action="store_true")
    args = parser.parse_args()
    asyncio.run(run_study(args))


if __name__ == "__main__":
    main()
