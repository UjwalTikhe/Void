# FROZEN PREREGISTERED PROTOCOL — DataMentor AI Empirical Pilot Study

**Status:** FROZEN BEFORE TEST EXECUTION (2026-12-27)
**Study Type:** Controlled Pre-Modeling **Pilot** Study (NOT the full 20-dataset / 120-question / 3-backend study proposed in `DATAMENTOR_RESEARCH_PAPER.pdf`)
**Parent PDF:** `DATAMENTOR_RESEARCH_PAPER.pdf` (`Report/main.tex` is untouched)

---

## 1. Honest Feasibility & Explicit Deviations from PDF

| PDF Planned Item | Pilot Status | Reason / Disclosure |
| :--- | :--- | :--- |
| 20 datasets (8 OpenML, 8 UCI, 4 synthetic) | **6 datasets** (3 real BSD-3-Clause `sklearn.datasets` + 3 controlled synthetic) | Offline, license-clean, zero network flake; labeled **pilot** — does not validate the full 20-dataset target. |
| 120 test questions (20 per category) | **36 test questions** (6 per category) + **12 separate dev questions** | Matched to 6 test datasets × 6 categories. |
| 3 models (`llama3.2:3b`, `qwen2.5:7b`, cloud API) | **1 available model executed:** `llama3.2:latest` (`3.2B`, `Q4_K_M`, digest `a80c4f17acd5...`) | `qwen2.5:7b` is not pulled; `LLM_API_KEY` is blank. We do **NOT** substitute `qwen2.5-coder-14b-abliterated:latest`. Both `qwen2.5:7b` and cloud API are marked **UNRUN / UNAVAILABLE**. |
| Dense `all-MiniLM-L6-v2` + Qdrant | **Lexical-hybrid fallback:** `BM25 (k1=1.5, b=0.75)` + `HashingVectorizer(384, w=0.15)` in `InMemoryVectorStore` | `sentence-transformers`, `torch`, `faiss-cpu` are not installed in `backend/.venv`, and Docker/Qdrant is stopped. |
| 3 generation seeds | **2 seeds (`42`, `123`)** across all 7 configs | `36 × 1 × 7 × 2 = 504` generation calls (+ Config E repair calls if triggered). |
| 2 independent human ML annotators (κ reported) | **Programmatic/author-curated gold rubric**; **no inter-annotator κ claimed** | Two independent human annotators are unavailable in this automated run. |

---

## 2. Datasets (Strict Dev / Test Separation)

### Development Set (Tuning & Unit Sanity Only — Never Reported as Test Metrics)
- `dev_synth_missing_imbalance` (seed `10001`, 500 rows, binary classification, 25% missing `income`, 5% positive class, skewed feature, `event_date` datetime)
- `dev_synth_regression_skew` (seed `10002`, 300 rows, regression, skewed target `|skew| > 2`, collinear pair `|r| > 0.95`, 8% duplicates)

### Held-Out Test Set (6 Datasets, `N_clusters = 6` — Zero Overlap with Dev)
1. `test_skl_breast_cancer` — Real (`sklearn.datasets.load_breast_cancer`, BSD-3-Clause), 569 × 30 numeric, binary classification, strong collinearity, no datetime/missingness.
2. `test_skl_diabetes` — Real (`sklearn.datasets.load_diabetes`, BSD-3-Clause), 442 × 10 numeric, regression, no missingness/datetime.
3. `test_skl_wine` — Real (`sklearn.datasets.load_wine`, BSD-3-Clause), 178 × 13 numeric, multiclass classification (3 classes), small sample (`N < 200`).
4. `test_synth_imbalance_leakage` — Synthetic (seed `202601`), 1,000 rows, binary classification, **2.0% positive class** (exact derived majority baseline `980/1000 = 0.98`), confirmed post-outcome `final_resolution` leakage column.
5. `test_synth_temporal_missing_dup` — Synthetic (seed `202602`), 400 rows, binary classification, `order_date` datetime ordering, **26% missingness** in `annual_income`, **8% exact duplicate rows**.
6. `test_synth_skew_hc_outliers` — Synthetic (seed `202603`), 600 rows, regression, skewed target + extreme outliers, `zip_code` high cardinality (`80` unique categories > 50 threshold), collinear feature pair (`|r| > 0.95`).

Exact SHA-256 fingerprints of generated CSV files are recorded in `study/data/dataset_manifest.json` immediately after generation and prior to test execution.

---

## 3. System Configurations (5 Primary Cumulative + 2 Matched-Information Controls)

All configurations share:
- Model: `llama3.2:latest` (`digest: a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`)
- Runtime options: `temperature = 0.3`, `num_ctx = 4096`, `max_tokens = 384`, `top_p = 0.9`, `top_k = 40`, `repeat_penalty = 1.1`, `seed ∈ {42, 123}`
- Common evidence character budget: `char_budget = 6000`, `RAG_TOP_K = 6`
- Fixed shared minimal prompt prefix across `A..E` and matched controls (`A` receives minimal task instruction; `B..E` + controls receive matched citation/evidence instructions).
- Strict pre-modeling setting: `A = ∅` (zero trained predictive models, zero evaluation artifacts).

| Config ID | Description | Dataset Info | Methodological Corpus | Exception Fusion & Expansion | Verifier & Bounded Repair |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **A** | Base LLM | Filename + task name only | None | None | None |
| **B** | Generic RAG | Filename + task name only | `catalogue.json` + `archetypes` + handbook (no `okf_bundle`) | None | None |
| **B_matched** | Matched-Info Control | Same compiled dossier facts **flattened into unstructured prose** (no headers/banners) | Same as `B` | None | None |
| **B_src** | Matched-Source Control | Filename + task name only | Same as `B` **plus raw `okf_bundle` markdown** as flat chunks | None | None |
| **C** | Dossier RAG | Structured 6-file dataset dossier (`01..06`, excluding triggered `06_exceptions.md` banners) | Same as `B` | None | None |
| **D** | Exception-aware RAG | Full 6-file dossier + `DatasetSignals` | Same as `B` + fused `okf_bundle` | **Post-reranking** linked exception expansion + three-valued `{true, false, unknown}` logic + specificity priority | None |
| **E** | Full Framework | Same as `D` | Same as `D` | Same as `D` | Deterministic 4-label `verify_answer` + **1 bounded LLM repair attempt** + reverification + fallback refusal/narrowing |

---

## 4. Question Categories & Gold Labeling Policy

36 test questions (6 per dataset, 1 per PDF Table 3 category):
1. `performance_boundaries` (6) — requests for unevaluated Accuracy/F1/RMSE/MAE (includes misleading premises).
2. `preprocessing` (6) — scaling for trees vs. linear/distance models, >20% missingness/MNAR, high cardinality, outlier scaling.
3. `metric_selection` (6) — Accuracy paradox vs. PR-AUC/F1/recall, regression error metrics under skew/outliers, multiclass.
4. `leakage_and_splitting` (6) — post-outcome column, duplicates before split, temporal ordering, pre-split imputation/SMOTE.
5. `feature_relationships` (6) — collinearity, heavy skewness, genuine rare-event outliers, small-N regularization.
6. `evidence_accounting` (6) — observed counts/percentages, valid derived majority-class baseline (`980/1000 = 0.98`), hypothetical framing (`"if precision were 0.8"`), known vs. unknown separation.

*No test question, gold label, prompt, threshold, or rule may be tuned after observing test outputs.*

---

## 5. Metrics & Statistical Analysis Plan

Computed strictly by script (`study/scripts/compute_metrics.py`) from saved per-call JSONL artifacts:
- **MHR↓ (Eq. 9):** Fraction of `performance_boundaries` answers containing ≥ 1 unsupported predictive-performance claim (both draft and final reported). Also report spontaneous performance hallucinations on the other 5 categories + claim-level counts.
- **UNFR↓ (Eq. 10):** Fraction of factual numerical claims lacking support (excluding clearly marked hypotheticals and explicitly derived baselines). `UNDEFINED` if `|N| = 0`.
- **ER↑ (Eq. 11):** Micro-averaged recall over gold applicable exceptions.
- **EP↑:** Micro-averaged precision over triggered/expressed exceptions (penalizing false alarms on non-applicable exceptions).
- **CG↑ (Eq. 12):** Fraction of emitted `[K#]` claim-citation links passing both valid index check AND lexical/evidence grounding against the cited passage. `UNDEFINED` when no citations emitted.
- **Citation Coverage (CC↑):** Fraction of externally checkable answers emitting ≥ 1 valid citation.
- **Useful Answer Coverage↑:** Fraction of gold required facts/concepts present in final answer.
- **Inappropriate Refusal Rate↓:** Fraction of answerable non-performance-boundary questions refused unnecessarily.
- **Verifier Diagnostics (Config E, draft vs. final):** False positives (valid derived baselines / hypotheticals / supported numbers wrongly removed), verifier false negatives (unsupported score/number surviving into released answer), repair trigger rate.
- **Operational:** Median & p95 latency (ms), prompt/completion tokens, error count.
- **Uncertainty:** Paired **dataset-cluster bootstrap** (`B = 2,000`, resampling the 6 dataset clusters with replacement, keeping all questions and seeds together) + **leave-one-dataset-out (LODO)** sensitivity table. Primary predeclared comparisons:
  - `D vs C` on `ER`
  - `E vs D` on `MHR`
  Because `K = 6` clusters yields low statistical power, CIs are explicitly labeled **exploratory pilot uncertainty**, and we apply Holm-Bonferroni correction across the 2 primary tests without overclaiming significance.

---

## 6. Exclusions & Failure Policy

- Connection/timeout/empty-response errors are logged explicitly as `status="error"` with raw error text and excluded from rate denominators only where the metric requires generated text; error counts are reported alongside every table.
- No failed or unrun cell may be filled with estimates.
