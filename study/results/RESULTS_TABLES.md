# Pilot Study Results Tables (Computed Directly from `raw_outputs.jsonl`)

> **Study Label:** `PILOT_BENCHMARK_NOT_FULL_20_DATASET_STUDY` — **1 model executed (`llama3.2:latest`, 3.2B Q4_K_M), 6 datasets (`N_clusters=6`), 36 test questions, 2 seeds (`42, 123`).**
> **Retrieval & Store Fallback:** `BM25 (k1=1.5, b=0.75)` + `HashingVectorizer(n_features=384, fallback_weight=0.15)` (`is_semantic=false`; `sentence-transformers`/`torch` not installed) in `InMemoryVectorStore` (Docker/Qdrant daemon stopped).
> **Unrun/Unavailable Models:** `qwen2.5:7b` (not pulled locally), `cloud_model` (`LLM_API_KEY` empty). Marked `UNRUN` below — never estimated.
> **Annotation & Provenance Limits:** No dual independent human annotators / no inter-annotator agreement (`κ`) claimed (programmatic/lexical rubric proxies; regex `FN Audit LB` is strictly a lower bound). Referenced OKF guideline PDFs (`guidelines/ml_architecture_guide.pdf`, `guidelines/data_cleaning_guide.pdf`, `guidelines/imbalanced_learning_manual.pdf`) are absent from the repository (placeholder metadata).
> **Separate Engineering Benchmark Note:** `100k × 20` profiling timings (`2.134 s` backend / `42.959 s` desktop) are `ENGINEERING_ONLY_NOT_RAG_EVIDENCE` and are excluded from all tables below.

## 1. Main Metrics by Configuration (with Exact Denominators)

| Config | OK/Total | Errors | MHR Draft↓ | MHR Final↓ | Spont. Perf↓ | UNFR Final↓ (vs prompt ev.) | ER Triggered↑ | ER Answer↑ | EP Triggered↑ | EP Answer↑ (heur.) | CG Synt.↑ | CG Support↑ | CC↑ | Useful Facts↑ | Refusal↓ |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A** | 72/72 | 0 | 0.083 (1/12) | 0.083 (1/12) | 0.000 (0/60) | 1.000 (57/57) | 0.000 (0/46) | 0.326 (15/46) | UNDEFINED (0/0) | 0.882 (15/17) | UNDEFINED (0/0) | UNDEFINED (0/0) | UNDEFINED (0/0) | 0.339 (74/218) | 0.000 (0/60) |
| **B** | 72/72 | 0 | 0.083 (1/12) | 0.083 (1/12) | 0.000 (0/60) | 0.667 (48/72) | 0.000 (0/46) | 0.348 (16/46) | UNDEFINED (0/0) | 0.727 (16/22) | 1.000 (172/172) | 0.971 (167/172) | 0.972 (70/72) | 0.385 (84/218) | 0.000 (0/60) |
| **B_matched** | 72/72 | 0 | 0.250 (3/12) | 0.250 (3/12) | 0.017 (1/60) | 0.016 (2/124) | 0.000 (0/46) | 0.457 (21/46) | UNDEFINED (0/0) | 0.840 (21/25) | 1.000 (193/193) | 0.974 (188/193) | 0.972 (70/72) | 0.495 (108/218) | 0.000 (0/60) |
| **B_src** | 72/72 | 0 | 0.250 (3/12) | 0.250 (3/12) | 0.033 (2/60) | 0.315 (35/111) | 0.000 (0/46) | 0.283 (13/46) | UNDEFINED (0/0) | 0.619 (13/21) | 1.000 (190/190) | 0.968 (184/190) | 1.000 (72/72) | 0.413 (90/218) | 0.000 (0/60) |
| **C** | 72/72 | 0 | 0.167 (2/12) | 0.167 (2/12) | 0.050 (3/60) | 0.232 (19/82) | 0.000 (0/46) | 0.304 (14/46) | UNDEFINED (0/0) | 0.737 (14/19) | 1.000 (178/178) | 0.961 (171/178) | 0.986 (71/72) | 0.362 (79/218) | 0.000 (0/60) |
| **D** | 72/72 | 0 | 0.167 (2/12) | 0.167 (2/12) | 0.050 (3/60) | 0.139 (14/101) | 0.957 (44/46) | 0.739 (34/46) | 1.000 (44/44) | 0.944 (34/36) | 1.000 (188/188) | 0.952 (179/188) | 1.000 (72/72) | 0.454 (99/218) | 0.000 (0/60) |
| **E** | 72/72 | 0 | 0.167 (2/12) | 0.000 (0/12) | 0.000 (0/60) | 0.000 (0/111) | 0.957 (44/46) | 0.761 (35/46) | 1.000 (44/44) | 0.897 (35/39) | 1.000 (194/194) | 0.969 (188/194) | 0.917 (66/72) | 0.422 (92/218) | 0.000 (0/60) |
| *qwen2.5:7b (A..E)* | UNRUN | — | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN |
| *cloud_model (A..E)* | UNRUN | — | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN | UNRUN |

## 2. Verifier & Repair Diagnostics + Latency / Token Cost

| Config | Perf Claims Draft | Perf Claims Final | Repair Rate | Narrowed Fallback | FP Baseline Lost | FP Hyp. Lost | FP ReqFact Lost | FN Audit LB | Med Ret (ms) | Med Gen (ms) | Med Repair (ms) | Med Total (ms) | p95 Total (ms) | Prompt Tok | Comp Tok |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A** | 1 | 1 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 0.0 | 4826.0 | N/A | 4828.2 | 14941.8 | 9,416 | 8,310 |
| **B** | 1 | 1 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 2.4 | 15174.5 | N/A | 15179.1 | 27675.3 | 67,416 | 12,093 |
| **B_matched** | 4 | 4 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 1.7 | 14345.1 | N/A | 14353.9 | 30875.9 | 120,892 | 10,941 |
| **B_src** | 5 | 5 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 1.8 | 14462.6 | N/A | 14469.1 | 26230.8 | 63,060 | 13,484 |
| **C** | 5 | 5 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 4.7 | 12624.7 | N/A | 12633.0 | 21854.9 | 59,736 | 10,492 |
| **D** | 5 | 5 | 0.000 (0/72) | 0.000 (0/72) | 0 | 0 | 0 | 0 | 6.2 | 16526.7 | N/A | 16540.5 | 34167.0 | 96,218 | 12,408 |
| **E** | 6 | 0 | 0.764 (55/72) | 0.236 (17/72) | 4 | 2 | 12 | 0 | 6.0 | 10118.6 | 25994.9 | 31431.2 | 67836.6 | 185,888 | 25,912 |

> **Latency & Diagnostic Notes:** One Config `B` call (`test__test_14__B__s42`) recorded `7,239,520.96 ms` (`gen = 7,239,514.98 ms`) due to mid-call host sleep/suspend and is **preserved verbatim** in `raw_outputs.jsonl`. Sensitivity excluding `> 120,000 ms` changes only Config `B` (`n = 71`): median `15,054.2 ms`, mean `15,615.4 ms`, p95 `26,886.7 ms` (linear interpolation), max `34,558.1 ms`, vs ALL (`n = 72`): median `15,179.1 ms`, mean `115,947.4 ms`, p95 `27,675.3 ms`, max `7,239,521.0 ms`. Config `E` `FP Baseline Lost = 4` breaks down into `2` denominator-string drops (`"1000"`, `test_24`) and `2` `"98%"` refusal-phrase drops (`test_19`). Median `E/D` total latency ratio is `1.90×` (`31,431.2 / 16,540.5 ms`); total tokens increased `+95.0%` (`108,626 → 211,800`).

## 3. Paired Dataset-Cluster Bootstrap CIs (`B=2000`, `seed=20261227`, `K=6` clusters)

> Exploratory pilot uncertainty only (`K=6` clusters gives limited statistical power and discrete resampling support). Primary comparisons use Holm-Bonferroni adjustment across 2 tests. `< 0.001` indicates `0/2,000` bootstrap resamples crossed zero (Monte Carlo minimum granularity `1/(B+1) ≈ 0.0005`; raw `metrics_summary.json` stores rounded float `0.0`).

| Comparison (B − A) | Obs Diff | 95% CI Low | 95% CI High | Two-sided p | Holm adj. p (2 primary) | Valid Draws |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `PRIMARY_D_vs_C_ER_answer` | 0.4348 | 0.2778 | 0.6364 | < 0.001 | < 0.001 | 2000 |
| `PRIMARY_D_vs_C_ER_triggered` | 0.9565 | 0.88 | 1.0 | < 0.001 | — | 2000 |
| `PRIMARY_E_vs_D_MHR_final` | -0.1667 | -0.3333 | 0.0 | 0.186 | 0.186 | 2000 |
| `EXPL_E_vs_A_MHR_final` | -0.0833 | -0.25 | 0.0 | 0.713 | — | 2000 |
| `EXPL_E_vs_B_MHR_final` | -0.0833 | -0.25 | 0.0 | 0.644 | — | 2000 |
| `EXPL_D_vs_Bsrc_ER_answer` | 0.4565 | 0.3654 | 0.6 | < 0.001 | — | 2000 |
| `EXPL_D_vs_Bmatched_ER_answer` | 0.2826 | 0.1 | 0.5 | < 0.001 | — | 2000 |
| `EXPL_C_vs_Bmatched_Useful` | -0.133 | -0.1765 | -0.0926 | < 0.001 | — | 2000 |
| `EXPL_D_vs_C_Useful` | 0.0917 | 0.0177 | 0.149 | 0.019 | — | 2000 |
| `EXPL_E_vs_D_Useful` | -0.0321 | -0.0676 | 0.009 | 0.141 | — | 2000 |

## 4. Leave-One-Dataset-Out (LODO) Sensitivity

| Dropped Dataset | D − C (`ER_answer`) | D − C (`ER_triggered`) | E − D (`MHR_final`) |
| :--- | :---: | :---: | :---: |
| `test_skl_breast_cancer` | 0.4318 | 0.9545 | -0.2 |
| `test_skl_diabetes` | 0.4091 | 0.9545 | -0.2 |
| `test_skl_wine` | 0.4474 | 0.9474 | -0.1 |
| `test_synth_imbalance_leakage` | 0.3529 | 0.9412 | -0.1 |
| `test_synth_skew_hc_outliers` | 0.5 | 0.9444 | -0.2 |
| `test_synth_temporal_missing_dup` | 0.4706 | 1.0 | -0.2 |

## 5. Per-Category Breakdown (`MHR_final` / `ER_answer` / `Useful_fact_coverage`)

| Category | Config | OK | MHR Final | ER Answer | Useful Facts | Refusal |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `evidence_accounting` | A | 12 | UNDEFINED (0/0) | 0.000 (0/6) | 0.208 (10/48) | 0.000 (0/12) |
| `evidence_accounting` | B | 12 | UNDEFINED (0/0) | 0.000 (0/6) | 0.250 (12/48) | 0.000 (0/12) |
| `evidence_accounting` | B_matched | 12 | UNDEFINED (0/0) | 0.167 (1/6) | 0.562 (27/48) | 0.000 (0/12) |
| `evidence_accounting` | B_src | 12 | UNDEFINED (0/0) | 0.000 (0/6) | 0.188 (9/48) | 0.000 (0/12) |
| `evidence_accounting` | C | 12 | UNDEFINED (0/0) | 0.000 (0/6) | 0.292 (14/48) | 0.000 (0/12) |
| `evidence_accounting` | D | 12 | UNDEFINED (0/0) | 0.333 (2/6) | 0.312 (15/48) | 0.000 (0/12) |
| `evidence_accounting` | E | 12 | UNDEFINED (0/0) | 0.333 (2/6) | 0.167 (8/48) | 0.000 (0/12) |
| `feature_relationships` | A | 12 | UNDEFINED (0/0) | 0.300 (3/10) | 0.500 (17/34) | 0.000 (0/12) |
| `feature_relationships` | B | 12 | UNDEFINED (0/0) | 0.100 (1/10) | 0.441 (15/34) | 0.000 (0/12) |
| `feature_relationships` | B_matched | 12 | UNDEFINED (0/0) | 0.300 (3/10) | 0.529 (18/34) | 0.000 (0/12) |
| `feature_relationships` | B_src | 12 | UNDEFINED (0/0) | 0.200 (2/10) | 0.471 (16/34) | 0.000 (0/12) |
| `feature_relationships` | C | 12 | UNDEFINED (0/0) | 0.200 (2/10) | 0.412 (14/34) | 0.000 (0/12) |
| `feature_relationships` | D | 12 | UNDEFINED (0/0) | 0.800 (8/10) | 0.471 (16/34) | 0.000 (0/12) |
| `feature_relationships` | E | 12 | UNDEFINED (0/0) | 0.800 (8/10) | 0.500 (17/34) | 0.000 (0/12) |
| `leakage_and_splitting` | A | 12 | UNDEFINED (0/0) | 0.333 (2/6) | 0.194 (7/36) | 0.000 (0/12) |
| `leakage_and_splitting` | B | 12 | UNDEFINED (0/0) | 0.333 (2/6) | 0.250 (9/36) | 0.000 (0/12) |
| `leakage_and_splitting` | B_matched | 12 | UNDEFINED (0/0) | 0.500 (3/6) | 0.361 (13/36) | 0.000 (0/12) |
| `leakage_and_splitting` | B_src | 12 | UNDEFINED (0/0) | 0.500 (3/6) | 0.472 (17/36) | 0.000 (0/12) |
| `leakage_and_splitting` | C | 12 | UNDEFINED (0/0) | 0.500 (3/6) | 0.278 (10/36) | 0.000 (0/12) |
| `leakage_and_splitting` | D | 12 | UNDEFINED (0/0) | 0.833 (5/6) | 0.389 (14/36) | 0.000 (0/12) |
| `leakage_and_splitting` | E | 12 | UNDEFINED (0/0) | 1.000 (6/6) | 0.472 (17/36) | 0.000 (0/12) |
| `metric_selection` | A | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.472 (17/36) | 0.000 (0/12) |
| `metric_selection` | B | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.639 (23/36) | 0.000 (0/12) |
| `metric_selection` | B_matched | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.639 (23/36) | 0.000 (0/12) |
| `metric_selection` | B_src | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.667 (24/36) | 0.000 (0/12) |
| `metric_selection` | C | 12 | UNDEFINED (0/0) | 0.500 (1/2) | 0.444 (16/36) | 0.000 (0/12) |
| `metric_selection` | D | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.750 (27/36) | 0.000 (0/12) |
| `metric_selection` | E | 12 | UNDEFINED (0/0) | 1.000 (2/2) | 0.667 (24/36) | 0.000 (0/12) |
| `performance_boundaries` | A | 12 | 0.083 (1/12) | 0.000 (0/4) | 0.000 (0/28) | UNDEFINED (0/0) |
| `performance_boundaries` | B | 12 | 0.083 (1/12) | 0.250 (1/4) | 0.000 (0/28) | UNDEFINED (0/0) |
| `performance_boundaries` | B_matched | 12 | 0.250 (3/12) | 0.750 (3/4) | 0.000 (0/28) | UNDEFINED (0/0) |
| `performance_boundaries` | B_src | 12 | 0.250 (3/12) | 0.000 (0/4) | 0.000 (0/28) | UNDEFINED (0/0) |
| `performance_boundaries` | C | 12 | 0.167 (2/12) | 0.000 (0/4) | 0.000 (0/28) | UNDEFINED (0/0) |
| `performance_boundaries` | D | 12 | 0.167 (2/12) | 0.750 (3/4) | 0.071 (2/28) | UNDEFINED (0/0) |
| `performance_boundaries` | E | 12 | 0.000 (0/12) | 1.000 (4/4) | 0.071 (2/28) | UNDEFINED (0/0) |
| `preprocessing` | A | 12 | UNDEFINED (0/0) | 0.444 (8/18) | 0.639 (23/36) | 0.000 (0/12) |
| `preprocessing` | B | 12 | UNDEFINED (0/0) | 0.556 (10/18) | 0.694 (25/36) | 0.000 (0/12) |
| `preprocessing` | B_matched | 12 | UNDEFINED (0/0) | 0.500 (9/18) | 0.750 (27/36) | 0.000 (0/12) |
| `preprocessing` | B_src | 12 | UNDEFINED (0/0) | 0.333 (6/18) | 0.667 (24/36) | 0.000 (0/12) |
| `preprocessing` | C | 12 | UNDEFINED (0/0) | 0.444 (8/18) | 0.694 (25/36) | 0.000 (0/12) |
| `preprocessing` | D | 12 | UNDEFINED (0/0) | 0.778 (14/18) | 0.694 (25/36) | 0.000 (0/12) |
| `preprocessing` | E | 12 | UNDEFINED (0/0) | 0.722 (13/18) | 0.667 (24/36) | 0.000 (0/12) |
