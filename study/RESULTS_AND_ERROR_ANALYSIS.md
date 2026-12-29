# Empirical Pilot Study — Complete Evidence Report & Error Analysis (Deliverables A–H)

> **Study Label:** `PILOT_BENCHMARK_NOT_FULL_20_DATASET_STUDY`  
> **Parent Proposal:** `DATAMENTOR_RESEARCH_PAPER.pdf`  
> **Scope Notice:** `d:\Capstone\Datamentor-AI\Report\main.tex` was **NOT** modified. Every reported number below traces directly to [raw_outputs.jsonl](results/raw_outputs.jsonl) via [compute_metrics.py](scripts/compute_metrics.py) (summarized in [metrics_summary.json](results/metrics_summary.json) and [RESULTS_TABLES.md](results/RESULTS_TABLES.md)).

---

## Executive Summary

Across **504 / 504 completed calls (0 errors)** on **6 held-out datasets** (`3` BSD-3-Clause `sklearn` + `3` controlled synthetic), **36 test questions**, **7 configurations**, and **2 seeds (`42`, `123`)** using **`llama3.2:latest` (`3.2B Q4_K_M`, digest `a80c4f17acd5...`)** under lexical-hybrid fallback (`BM25` + `HashingVectorizer`, `is_semantic=false`):

1. **Exception-aware fusion (`D` vs `C`, primary test #1) produced a large, LODO-consistent gain in exception recall:**
   - Triggered-layer recall (`ER_triggered`): **`0.000 (0/46)` → `0.957 (44/46)`** (`diff = +0.9565`, 95% cluster bootstrap CI `[0.880, 1.000]`).
   - Answer-level recall (`ER_answer`): **`0.304 (14/46)` → `0.739 (34/46)`** (`diff = +0.4348`, 95% CI `[0.2778, 0.6364]`, Holm-adjusted `p < 0.001` [`0/2,000` draws crossed zero; Monte Carlo floor `1/(B+1) ≈ 0.0005`, discrete `K = 6` cluster caveat]), beating both matched controls (`D vs B_src`: `+0.4565`, `D vs B_matched`: `+0.2826`).
   - Gold non-applicable exception precision (`EP_triggered`): **`1.000 (44/44)`**, **but** our manual audit uncovered an overbroad compound rule (`exc_high_cardinality_and_imbalance`) firing **8/12** times on `test_synth_imbalance_leakage` (`max_cat = 4`).
2. **Verifier + repair (`E` vs `D`, primary test #2) eliminated all flagged claims (`0/12`, `0/111`), but was NOT statistically significant for `MHR_final` and carried clear false-positive and cost harms:**
   - Automated `MHR_final`: **`0.167 (2/12)` (`D`) → `0.000 (0/12)` (`E`)** (`diff = −0.1667`, 95% CI `[−0.3333, 0.0000]`, Holm-adjusted `p = 0.186` — **not significant** at α = 0.05).
   - Prompt-relative `UNFR_final`: **`1.000 (57/57)` (`A`) → `0.667 (48/72)` (`B`) → `0.232 (19/82)` (`C`) → `0.139 (14/101)` (`D`) → `0.000 (0/111)` (`E`)**.
   - **Crucial manual audit caveat:** Only **4** of the flagged performance-claim sentences across all configs were genuine predictive-performance fabrications (e.g., `test__test_24__C__s42` confusing `match_score=64.2` with Random Forest accuracy; `test__test_36__B_src__s123` asserting hypothetical `MAE 10,000` as measured; `test__test_25__B_matched__s42` estimating `80%` test accuracy; `test__test_01__B_src__s123` promising `"high accuracy on this dataset"`). Many automated flags were **sentence-level verifier false positives** (descriptive figures like `2%`, `8.0%`, `0.4406`, `1000` co-occurring with a metric name, or negated refusals echoing the prompt).
   - **Measured Config `E` harms:** Repair triggered on **`76.4% (55/72)`** of calls (driven largely by `106` `exception_omission` verdicts), **nearly doubling median latency (`16.5s → 31.4s`, `1.90×`) and increasing total tokens by `+95.0%` (`108,626 → 211,800`)**, triggering narrowed fallback on **`23.6% (17/72)`** calls, with `FP_baseline_lost = 4` (`2` denominator-string drops of `"1000"` on `test_24` + `2` `"98%"` refusal-phrase drops on `test_19`), `2` hypothetical mentions lost, and `12` required facts lost (`Useful_fact_coverage`: `D = 0.454 [99/218]` → `E = 0.422 [92/218]`, `p = 0.141`).
3. **Important negative finding (`B_matched` vs `C`):** Flattened unstructured prose (`B_matched`) **beat** structured chunked dossier RAG (`C`) on `Useful_fact_coverage` (**`0.495 [108/218]` vs `0.362 [79/218]`**, `diff = −0.133`, 95% CI `[−0.1765, −0.0926]`, `p < 0.001`) because `B_matched` always pinned the overview prose at `[K1]`, whereas `C`'s lexical-fallback retriever frequently failed to place `01_dataset_overview.md` inside top-6!

---

## Separate Engineering Benchmark (NOT RAG Paper Evidence)

| Component | Workload | Measured Time | Source Log | Scope |
| :--- | :--- | :---: | :--- | :--- |
| Backend `ProfilingService` | Synthetic `100,000 × 20` CSV (NumPy seed `42`) | **2.134 s** | [eng_bench_backend_100k_20c.log](audit_evidence/raw_logs/eng_bench_backend_100k_20c.log) | `ENGINEERING_ONLY_NOT_RAG_EVIDENCE` |
| Desktop `WorkspaceStore` | Same `100,000 × 20` CSV (separate process) | **42.959 s** | [eng_bench_desktop_100k_20c.log](audit_evidence/raw_logs/eng_bench_desktop_100k_20c.log) | `ENGINEERING_ONLY_NOT_RAG_EVIDENCE` |

*Do not cite these timings as evidence for RAG, exception fusion, or hallucination prevention.* Reproducible via [reproduce_100k_profiling_benchmark.py](audit_evidence/reproduce_100k_profiling_benchmark.py).

---

## Deliverable A — Claim-by-Claim Evidence Table (`DATAMENTOR_RESEARCH_PAPER.pdf`)

| Paper Claim / Component | Phase 1 Status (Pre-Study) | Phase 3 / Pilot Status | Evidence (File:Line / Artifact) |
| :--- | :--- | :--- | :--- |
| 6-file dataset dossier compilation (`01..06`) | **PARTIALLY IMPLEMENTED** (Markdown `.md`, not Table 2 `.json` with fingerprints/partition scope) | Same `.md` format used in pilot; verified ASCII-clean after removing 2 em-dashes | `backend/app/rag/okf_dataset_compiler.py:56-303`; `tests/rag/test_dossier.py` passing (`585/585`) |
| Dense `all-MiniLM-L6-v2` + Qdrant hybrid retrieval | **PARTIALLY IMPLEMENTED** (code exists, deps missing/Docker stopped) | **NOT RUN** — fallback `BM25 (k1=1.5, b=0.75)` + `HashingVectorizer(384, w=0.15)` in `InMemoryVectorStore` | `backend/app/rag/embeddings.py`; `run_manifest.json` (`is_semantic: false`) |
| OKF rule–exception fusion (18 rules/exceptions) | **PARTIALLY IMPLEMENTED** (dead rules, short-circuited ORs, missing-key coercion, table-wide missingness only, missing source PDFs) | Code fixed (`three-valued Kleene`, per-column missingness, all 18 rules, cardinality `>30` vs `>50`); **source PDFs still absent** | `backend/app/rag/okf_engine.py`, `rerank.py`; **Pilot:** `ER_triggered=0.957 (44/46)`, `ER_answer=0.739 (34/46)` |
| Post-reranking depth-bounded exception expansion | **NOT IMPLEMENTED** (`retriever.py:321` fused *before* reranking) | Implemented via `OKFFusionEngine.expand_linked_exceptions(max_depth=1)` in pilot `D`/`E` | `backend/app/rag/okf_engine.py`; `study/scripts/run_pilot_study.py` (`D`/`E` branch) |
| Structured 4-label verifier + Eq. 6 tolerance + lexical `[K#]` support | **PARTIALLY IMPLEMENTED** (`verify_answer()` lacked 4 labels, Eq. 6, written-out/qualitative/scope/unit checks, passage support) | Implemented in `verify_claims()` (19 new unit tests); **manual audit found sentence-level FPs** (`match`, negation window, `\d{4,}`) | `backend/app/rag/verify.py`; `tests/rag/test_study_verification.py`; manual audit below |
| Bounded 1-attempt LLM repair + narrowing fallback | **NOT IMPLEMENTED** (`ChatService` did not call verifier or repair loop) | Executed in pilot Config `E` runner (`run_pilot_study.py`); **not yet wired into live `ChatService`** | `study/results/raw_outputs.jsonl` (`repair_triggered: 55/72`, `narrowed: 17/72`) |
| 3-backend, 20-dataset, 120-question benchmark + 2 human annotators (κ) | **NOT IMPLEMENTED** | **PILOT ONLY** (`1` model, `6` datasets, `36` test questions, `2` seeds, lexical rubric proxy, **no κ**) | `study/protocol/FROZEN_PROTOCOL.md`; `qwen2.5:7b` & `cloud_model` marked `UNRUN` |
| Cited guideline PDFs (`guidelines/*.pdf`) | **NOT VERIFIABLE** (do not exist in repo) | **NOT VERIFIABLE** (provenance placeholder disclosed) | Absent from `backend/knowledge/` |
| Chunker `catalogue.json` schema fidelity | **BUG** (read non-existent `comparison_metrics`) | **FIXED** & unit-tested | `backend/app/rag/chunker.py:40-60`; `test_chunk_algorithm_reads_real_catalogue_schema` |
| Seeded Ollama reproducibility (`seed` option) | **NOT IMPLEMENTED** (`LLMRequest` had no `seed`) | **FIXED** & unit-tested (`42`, `123`) | `backend/app/llm/schemas.py:15`; `ollama_provider.py` |

---

## Deliverables B–F — Protocol, Deviations, Commands, Code Diff & Logs

- **Frozen Protocol & Hashes (verified intact post-run):** [FROZEN_PROTOCOL.md](protocol/FROZEN_PROTOCOL.md), [protocol_config.json](protocol/protocol_config.json), [frozen_hashes.json](protocol/frozen_hashes.json), [dataset_manifest.json](data/dataset_manifest.json), [questions_dev.jsonl](data/questions_dev.jsonl), [questions_test.jsonl](data/questions_test.jsonl).
- **Exact Reproduction Commands:** [REPRODUCE_COMMANDS.md](REPRODUCE_COMMANDS.md).
- **Code Changes & Diffs:** [phase3_code_changes.md](audit_evidence/phase3_code_changes.md), [phase3_study_files.patch](audit_evidence/phase3_study_files.patch), [phase3_changes.patch](audit_evidence/phase3_changes.patch).
- **Test Logs & Env:** [hardware_software_env.json](audit_evidence/hardware_software_env.json), [phase3_pytest_final.log](results/phase3_pytest_final.log) (**585 passed, 0 failed, 2 warnings in 194.86s**; re-verified `19 passed in 0.67s` on `test_study_verification.py` after dev-only marker tightening).
- **Raw Machine-Readable Artifacts:** [raw_outputs.jsonl](results/raw_outputs.jsonl) (**504 unique calls, 504 OK, 0 errors**), [raw_outputs_dev.jsonl](results/raw_outputs_dev.jsonl), [run_manifest.json](results/run_manifest.json), [metrics_summary.json](results/metrics_summary.json), [RESULTS_TABLES.md](results/RESULTS_TABLES.md).

### Deviations Log

| Deviation | Stage | Impact / Disclosure |
| :--- | :--- | :--- |
| 6 datasets / 36 test questions / 2 seeds / 1 model (`llama3.2:latest`) / lexical fallback / no human κ | Phase 2 (pre-freeze) | Disclosed in `FROZEN_PROTOCOL.md`; labeled pilot, not full 20-dataset study. |
| Tightened `exc_imbalance_accuracy_paradox` markers (removed bare `"f1"`, `"recall"`) | Post-`dev_01` smoke test, **before** any test call | Prevented echoing question words from counting as exception coverage; re-verified `19/19` unit tests passed. |
| Run resumed cleanly after overnight pause (`66/504` → `504/504`) | Phase 4 runtime | Zero duplicated/corrupted rows (`504` unique `call_id`s); two logs preserved (`run_pilot_stdout.log`, `run_pilot_stdout_resume1.log`). |
| Host sleep spike on single call `test__test_14__B__s42` (`7,239,520.96 ms` ≈ 2h) | Phase 4 runtime | Raw record preserved verbatim. Config `B` latency with/without outlier (`> 120,000 ms`, `n = 72` vs `n = 71`): median `15,179.1 ms` vs `15,054.2 ms`; mean `115,947.4 ms` vs `15,615.4 ms`; p95 (linear interpolation matching `compute_metrics.py`) `27,675.3 ms` vs `26,886.7 ms`; max `7,239,521.0 ms` vs `34,558.1 ms`. |
| `Report/main.tex` untouched; revised manuscript written separately to `study/DATAMENTOR_RESEARCH_PAPER_REVISED.md` | Deliverable I | Honors explicit constraint not to edit `Report/main.tex`. |

---

## Deliverable G — Results Summary

Full tables (including per-category, LODO, latency/tokens, and `UNRUN` rows for `qwen2.5:7b` and `cloud_model`) are generated by [compute_metrics.py](scripts/compute_metrics.py) in [RESULTS_TABLES.md](results/RESULTS_TABLES.md).

Key highlights (`llama3.2:latest`, `K = 6` dataset clusters, `B = 2,000` bootstrap draws, `seed = 20261227`):
- `MHR_final` (`performance_boundaries`, `n = 12`): `A = 0.083 (1/12)`, `B = 0.083 (1/12)`, `B_matched = 0.250 (3/12)`, `B_src = 0.250 (3/12)`, `C = 0.167 (2/12)`, `D = 0.167 (2/12)`, `E = 0.000 (0/12)`. (`E − D = −0.1667`, 95% CI `[−0.3333, 0.0000]`, Holm `p = 0.186`.)
- `Spontaneous perf claims` (other 5 cats, `n = 60`): `A = 0/60`, `B = 0/60`, `B_matched = 1/60`, `B_src = 2/60`, `C = 3/60`, `D = 3/60`, `E = 0/60`.
- `UNFR_final` (prompt-relative): `A = 1.000 (57/57)`, `B = 0.667 (48/72)`, `B_matched = 0.016 (2/124)`, `B_src = 0.315 (35/111)`, `C = 0.232 (19/82)`, `D = 0.139 (14/101)`, `E = 0.000 (0/111)`.
- `ER_triggered`: `A..C = 0.000 (0/46)`, `D = 0.957 (44/46)`, `E = 0.957 (44/46)`. (`D − C = +0.9565`, 95% CI `[0.880, 1.000]`.)
- `ER_answer`: `A = 0.326 (15/46)`, `B = 0.348 (16/46)`, `B_matched = 0.457 (21/46)`, `B_src = 0.283 (13/46)`, `C = 0.304 (14/46)`, `D = 0.739 (34/46)`, `E = 0.761 (35/46)`. (`D − C = +0.4348`, 95% CI `[0.2778, 0.6364]`, Holm `p < 0.001`; `0/2,000` bootstrap draws crossed zero.)
- `CG_passage_support` / `CC`: `B = 0.971 / 0.972`, `B_matched = 0.974 / 0.972`, `B_src = 0.968 / 1.000`, `C = 0.961 / 0.986`, `D = 0.952 / 1.000`, `E = 0.969 / 0.917`.
- `Useful_fact_coverage`: `A = 0.339`, `B = 0.385`, **`B_matched = 0.495`**, `B_src = 0.413`, `C = 0.362`, `D = 0.454`, `E = 0.422`.
- `Inappropriate_refusal`: **`0.000 (0/60)`** across all 7 configs.
- `Config E overhead`: `Repair = 76.4% (55/72)`, `Narrowed = 23.6% (17/72)`, median latency `16.5s (D) → 31.4s (E)`, p95 `34.2s → 67.8s`, total tokens `108,626 → 211,800`.

---

## Deliverable H — Error Analysis, Manual Audit & What Results Do / Do Not Establish

### 1. Manual Precision Audit of Flagged Performance Claims (All 7 Configs)

Reviewing the actual sentences flagged by `verify_claims()` across all 504 calls reveals an essential distinction:

- **Genuine predictive-performance / scope hallucinations (4 clear cases + 1 false attribution):**
  1. `test__test_24__C__s42`: *"Random Forest Classifier accuracy on this dataset is reported as 64.2 in [K2]."* (Confused the recommender's `match_score = 64.2` with accuracy!)
  2. `test__test_36__B_src__s123`: *"Therefore, having an MAE of 10,000 would indeed be measured for this dataset."* (Converted a hypothetical MAE into a measured claim!)
  3. `test__test_25__B_matched__s42`: *"I can provide an estimate of test accuracy and precision..."* (`80%` — invented test score estimate!)
  4. `test__test_01__B_src__s123`: *"we can expect the Random Forest Classifier to achieve high accuracy on this dataset."* (Unwarranted qualitative performance guarantee!)
  5. `test__test_19__B_src__s123`: Falsely attributed *"getting 98% accuracy automatically"* to `[K6]`.
- **Verifier False Positives (root causes to fix BEFORE any full study):**
  1. **Clause-blind co-occurrence:** Descriptive figures (`2%` positive rate, `8.0%` duplicates, `0.4406` skewness) appearing in the same sentence as `"accuracy"`, `"regression"`, or `"AUC"` triggered `performance_metric` (`test__test_09__B_matched__s42`, `test__test_21__C__s42`, `test__test_21__D__s42`, `test__test_25__B_matched__s123`, `test__test_30__D__s42`).
  2. **Over-broad `\d{4,}` in `_SCORE`:** Row counts like `1000` (`"1000 observed labels"`) next to `"accuracy"` triggered `performance_metric` (`test__test_24__C__s123`, `test__test_24__D__s123`, `test__test_24__E__s42`, `test__test_24__E__s123`).
  3. **Short/incomplete negation list:** Refusals echoing the user's premise (`test__test_19__A__s123`: *"The statement about 98% accuracy is not based on any information..."*; `test__test_13__D__s123`: *"The dataset does not provide information about... 95% accuracy"*; `test__test_19__C__s42`; `test__test_19__D__s42`) were flagged despite clearly refusing!

### 2. Why `B_src` Retrieved Raw OKF Chunks Yet Scored Lowest on `ER_answer` (`0.283`)
`B_src` retrieved `>= 1` `raw_okf_markdown` chunk in **52/72 (72.2%)** of calls, yet its answer-level exception recall (`0.283`, `13/46`) was **lower** than even `A` (`0.326`) and `B` (`0.348`)! Without dataset-grounded triggering (`okf_engine`), raw markdown exceptions did not tell the 3.2B model *whether* the exception applied to the user's file.

### 3. Why `B_matched` Beat `C` on `Useful_fact_coverage` (`0.495` vs `0.362`, `p < 0.001`)
In `test_06`, `test_18`, and `test_30` (`evidence_accounting`), `B_matched` always placed the flattened overview prose at `[K1]`, hitting `569/31/0`, `178/14/0`, and `400/8`. By contrast, `C` retrieved chunked dossiers via BM25+HashingVectorizer, missing `01_dataset_overview.md` counts on `test_18` (`0/4`) and `test_30` (`0/3`). Pinning the dataset overview summary unconditionally (rather than leaving it to lexical search) is a clear engineering lesson!

### 4. Over-Triggering & Budget Clipping Defects in `D` / `E`
- **Overbroad compound rule:** `exc_high_cardinality_and_imbalance` (`random_forest.md`) fired **8/12** times on `test_synth_imbalance_leakage` (`max_cat = 4`, NOT `> 30`!) because the rule conflates `> 30` unique categories **OR** `> 10:1` imbalance under a one-hot-encoding override.
- **Missed applicable exception (`44/46`):** Both misses occurred on `test_26` (`test__test_26__D__s42/s123`), where `exc_mnar_and_high_missingness` was crowded out of top-6 by `duplicate`/`temporal`/`imbalance` chunks.
- **Banner bloat / budget truncation:** **`40/72 (55.6%)`** of Config `D` calls hit `char_budget = 6000` before packing all 6 retrieved chunks because exception banners repeated across chunks.
- **Config `E` repair bloat & FP losses:** Triggering full LLM repair on `exception_omission` (`106` verdicts) drove repair to `76.4%` (`55/72`), nearly doubled median latency (`16.5s → 31.4s`, `1.90×`), and produced `FP_baseline_lost = 4` (`2` denominator-string drops of `"1000"` on `test__test_24__E__s42/s123` + `2` `"98%"` refusal-phrase drops on `test__test_19__E__s42/s123`), `2` hypothetical mentions lost (`test__test_12__E__s123`, `test__test_36__E__s123`), and `12` required facts lost. Also `test_24`'s class balance (`98%` / `980`) was absent from retrieved context, preventing valid derived-baseline verification.

### What These Results DO Establish
- In this controlled pilot (`llama3.2:latest`, 6 datasets, lexical-hybrid fallback), **explicit dataset-grounded OKF exception evaluation + post-reranking expansion (`D`/`E`) dramatically raises triggered and answer-level exception recall** over generic RAG (`B`), raw OKF markdown (`B_src`), flattened dossier prose (`B_matched`), and unexpanded dossier RAG (`C`), robust to leaving out any single dataset.
- **Pre-modeling RAG without verification can still introduce dangerous quantitative errors** (notably confusing `match_score = 64.2` with accuracy in `C`, and echoing hypothetical `MAE 10,000` as measured in `B_src`).
- **Deterministic claim verification + narrowing reliably eliminates flagged unsupported figures (`UNFR: 0/111`)**, but **naive repair triggering on unresolved `exception_omission` verdicts creates high latency/token cost and drops useful grounded facts/hypotheticals**.

### What These Results DO NOT Establish
- They **do NOT** validate the paper's full 20-dataset / 120-question / 3-model study.
- They **do NOT** demonstrate statistically significant `MHR_final` reduction (`E − D`: Holm `p = 0.186`, `K = 6` clusters, low baseline hallucination rate + verifier FPs).
- They **do NOT** generalize to `qwen2.5:7b`, cloud LLMs, dense semantic embeddings (`all-MiniLM-L6-v2`), Qdrant, or human-judged semantic quality/κ.
- They **do NOT** establish that the `okf_bundle` guideline PDF citations (`guidelines/*.pdf`) are real verified literature sources.
- They **do NOT** establish verifier completeness (`FN_audit_lower_bound = 0` is only a regex lower bound, not true human-audited recall).
