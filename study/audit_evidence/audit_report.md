# Audit Evidence & Step 1 Codebase Inspection

**Git commit audited:** `ed5c729bc713400d0c6e711b0c36e829c1e07ae1`
**Date:** 2026-12-27 (`+05:30`)
**Scope note:** `Report/main.tex` was **NOT** edited.

---

## A. Preserved Raw Logs & Reproducible Commands

| Artifact / Check | Exact Command | Result | Raw Log |
| :--- | :--- | :--- | :--- |
| Backend root pytest | `cd Project/backend; .\.venv\Scripts\python.exe -m pytest --tb=short -q` | Collection error on `smoke_test.py` (`ConnectionRefusedError` to `localhost:8000`) | `raw_logs/backend_pytest_root_collection_error.log` |
| Backend test suite | `cd Project/backend; .\.venv\Scripts\python.exe -m pytest tests --tb=short -q` | **565 passed, 1 failed, 2 warnings** (`174.35s`) — fails `tests/rag/test_dossier.py:80` (`isascii()` due to `'—'` in `fairness_and_evaluation_traps.md`) | `raw_logs/backend_pytest_tests.log` |
| Desktop test suite | `cd Project/desktop; $env:QT_QPA_PLATFORM="offscreen"; .\desktop_venv\Scripts\python.exe -m pytest tests --tb=short -q` | **79 passed, 0 failed** (`84s`, exit 0) | `raw_logs/desktop_pytest_tests.log` |
| Frontend tsc + vitest | `cd Project/frontend; npx tsc --noEmit; npm test -- --run` | `TS6310` on `tsconfig.node.json`; Vitest: `No test files found` (0 test files) | `raw_logs/frontend_tsc_vitest.log` |
| Frontend production build | `cd Project/frontend; npx tsc --noEmit; npm run build` | `tsc -b && vite build` passed (`3017 modules`, `16.79s`) | `raw_logs/frontend_build.log` |
| **Engineering Benchmark ONLY** (Backend 100k x 20) | `python study/audit_evidence/reproduce_100k_profiling_benchmark.py backend` | **`2.134s`** | `raw_logs/eng_bench_backend_100k_20c.log` |
| **Engineering Benchmark ONLY** (Desktop 100k x 20) | `python study/audit_evidence/reproduce_100k_profiling_benchmark.py desktop` | **`42.959s`** | `raw_logs/eng_bench_desktop_100k_20c.log` |

> **IMPORTANT LABEL:** The 100,000 × 20 profiling timings (`2.134s` backend Pandas vs. `42.959s` desktop pure-Python) are a **separate engineering benchmark for tabular profiling throughput only**. They are **NOT** evidence for any RAG, exception-fusion, citation-groundedness, or hallucination-reduction claim in `DATAMENTOR_RESEARCH_PAPER.pdf`.

---

## B. Step 1 Actual Implementation Audit (File/Line Evidence & Gaps)

### 1. Dossier Compiler (`backend/app/rag/okf_dataset_compiler.py`)
- **Implemented:** Lines 56–98 write 6 Markdown files (`01_dataset_overview.md`, `02_data_quality.md`, `03_target_and_task.md`, `04_preprocessing_plan.md`, `05_model_recommendations.md`, `06_exceptions.md`) from `DatasetProfileModel` and `AnalysisResultModel`.
- **Gaps vs. PDF Table 2:**
  - Writes `.md` prose, NOT structured `.json` (`01_schema.json`..`06_provenance.json`).
  - Lacks per-number stable IDs, explicit units, explicit denominators, dataset fingerprint/hash, compiler version, computation partition scope (`train`/`dev` vs. `test`), and structured artifact registry (`A = ∅`).
  - `06_exceptions.md` triggers exceptions via `OKFFusionEngine.evaluate_active_exceptions()` which suffers from the gaps in §3 below.

### 2. Chunking, Retrieval & Reranking (`chunker.py`, `ingest.py`, `bm25.py`, `embeddings.py`, `vector_store.py`, `hybrid.py`, `retriever.py`, `rerank.py`, `compose.py`)
- **Implemented:**
  - `ingest.py:111-143` loads `catalogue.json` (`18` algorithms), `archetypes/corpus.json` (`8,224` bytes), inline `DATA_ANALYTICS_KNOWLEDGE_BASE` (`29,375` bytes), and OKF fused chunks.
  - `bm25.py:15-66`: Okapi BM25 (`k1=1.5`, `b=0.75`).
  - `hybrid.py:27-92`: RRF (`RRF_K=10`, `SEMANTIC_WEIGHT=1.0`, `FALLBACK_SEMANTIC_WEIGHT=0.15`).
  - `rerank.py:163-243`: Arithmetic reranking bounded to `[-0.6, +0.6]` with `+0.4` `ACTIVE_EXCEPTION_BOOST` and `-0.35` mismatch penalties.
  - `compose.py:51-89`: Whole-passage budget packing (`RAG_CONTEXT_CHAR_BUDGET=6000`) with `[K1]`, `[K2]` labels.
- **Bugs & Gaps:**
  - **Bug in `chunker.py:41-48`:** Reads `algorithm.get("comparison_metrics", {})`, which **does not exist** in `catalogue.json`. Every `algo_*_comp` chunk emits blank `Interpretability:` / `Speed:` and wrong `Handles Categorical: False`, `Handles Missing: False`!
  - **Missing Dependencies:** `sentence-transformers`, `torch`, and `faiss-cpu` are NOT installed in `backend/.venv`. `EmbeddingService.is_semantic` is `False`, so hybrid search currently runs `BM25 + HashingVectorizer (weight=0.15)` (lexical-only fallback, NOT dense semantic embeddings).
  - **Vector Store Offline:** Docker is stopped; Qdrant is unreachable, so `InMemoryVectorStore` is used.
  - **Ordering Gap:** `retriever.py:321-322` calls `_fuse()` *before* `rerank()`, rather than post-reranking exception expansion (PDF §4.4).
  - **No Expansion Depth Control / Matched-Info Control:** No flag to flatten dossier facts into text or toggle exception expansion while holding evidence budget fixed.

### 3. OKF Exception Fusion (`backend/app/rag/okf_engine.py`, `backend/knowledge/okf_bundle/`)
- **Implemented:** Parses 12 YAML-frontmatter `.md` concepts into `OKFFusedDocument` (`fused_<concept_id>`). Links standalone chunks via `fused_for()` (`>=2` shared keywords, `>=1` unique owner).
- **Bugs & Gaps:**
  - **No three-valued logic (`{true, false, unknown}`):** `evaluate_active_exceptions()` (`okf_engine.py:332-412`) returns boolean triggers only; missing context keys default to `0.0` / `False` (`rerank.py:118-128`).
  - **Unreachable / Dead Exception Rules:** `if/elif` checks (`okf_engine.py:357-400`) only look for substrings `missing`, `cardinality`, `skew`, `imbalan`, `duplicate`, `small`/`row`, `time`/`temporal`/`series`/`seasonal`, `text`/`token`/`language`. Consequently:
    - `exc_tree_models_no_scaling` (`feature_scaling.md`: `"Recommended or selected model is Decision Tree, Random Forest, or Gradient Boosting"`) **never triggers**!
    - `exc_ordinal_trap_nominal` (`categorical_encoding.md`) **never triggers**!
    - `exc_smote_leakage_and_boundary_overlap` (`class_imbalance.md`: `"SMOTE applied prior to Train/Test Split OR Severe class overlap..."`) **never triggers**!
    - Multi-condition `OR` rules like `exc_skewed_and_multicollinear` (`"skewness ... OR multicollinearity"`) and `exc_high_cardinality_and_imbalance` (`"> 30 categories OR imbalance > 10:1"`) short-circuit on the first `elif` branch and ignore multicollinearity / imbalance!
  - **Threshold Mismatch:** `random_forest.md` specifies `> 30` unique categories, `categorical_encoding.md` specifies `> 50`, `quality_fairness/service.py:194` warns at `> 50`, while `profiling/service.py:226` sets `is_high_cardinality` only at `> 100`.
  - **Placeholder Provenance Citations:** None of `guidelines/ml_architecture_guide.pdf`, `guidelines/data_cleaning_guide.pdf`, or `guidelines/imbalanced_learning_manual.pdf` exist in the repository. They must be disclosed as internal curated rule placeholders, not verifiable external PDFs.
  - **ASCII Test Failure:** `fairness_and_evaluation_traps.md` contains em-dash `'—'` at chars 1422 and 2307, breaking `tests/rag/test_dossier.py:80`.

### 4. Verifier & Repair (`backend/app/rag/verify.py`, `backend/app/engines/groundedness/service.py`)
- **Implemented:** `verify.py` checks `is_performance_claim` (`_METRIC` + `_SCORE`), flat `_values(evidence)` float matching, `[K#]` index range (`1..citation_count`), ASCII chart/scaffolding removal, artifact renaming, and failed-tool table stripping.
- **Bugs & Gaps:**
  - **Rejects Valid Derived Baselines:** `is_performance_claim()` strips `"predicting the negative class gives 98% accuracy"` (`9800/10000 = 0.98`) identically to `"the random forest achieved 96% accuracy"`.
  - **Rejects Clearly Marked Hypotheticals:** `"if precision were 0.8"` triggers `is_performance_claim()` and is wrongly deleted!
  - **Misses Scope Mismatches & Unit/Denominator Errors:** Flat `set[float]` cannot tell `"95% missingness"` from `"95% of rows"` or a training score from a held-out test claim.
  - **Index-Only Citation Check:** `[K1]` is accepted if `1 <= 1 <= citation_count`, without verifying passage support.
  - **No 4-Label Claim Taxonomy** (`supported`, `unsupported`, `contradicted`, `unresolved`), **no Eq. 6 tolerance formula** (`|x_hat - x| <= eps_abs + eps_rel * |x|`), **no rule-constraint check**, and **no qualitative/written-out performance claim detection** (`"ninety-four percent accuracy"`, `"near-perfect accuracy"`).
  - **Disconnected `GroundednessService`:** `ChatService` never calls `GroundednessService`; `GroundednessService` is only used inside `ExplanationService`.

### 5. Service Orchestration & Logging (`backend/app/engines/chat/service.py`, `conversation_repository.py`, `ollama_provider.py`, `llm/schemas.py`)
- **Implemented:** `ChatService._prepare_turn()` -> `_stream_reply()` / `_narrate()` -> `_finalize()` -> MongoDB `conversations`.
- **Gaps:**
  - No bounded LLM regeneration repair loop (only deterministic regex stripping).
  - No audit record storing pre-verification draft, extracted claims, verifier labels, repair actions, latency, or token usage.
  - `LLMRequest` (`llm/schemas.py`) and `OllamaProvider._payload()` lack a `seed` option for reproducible generations.
  - `OpenAIProvider` and `GeminiProvider` have no API key in `backend/.env` and do not override `stream()`.
