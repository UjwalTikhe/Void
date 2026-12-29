# Final Evidence-Based QA Audit Report — DataMentor AI Pilot Study

**Audit Timestamp:** `2026-12-27`  
**Audit Mode:** Strictly read-only on all existing protocol, raw data, metrics, logs, reports, and `Report/main.tex`.  
**Scratch Recomputation Path:** `C:\Users\ujwal\.gemini\antigravity\brain\7c2899af-14d0-4216-ab9c-3b2cc9b0b7be\scratch\qa_recompute\` (original `study/results/` untouched).  
**Git Revision:** `HEAD = ed5c729bc713400d0c6e711b0c36e829c1e07ae1` (**dirty working tree** containing prior uncommitted assistant-upgrade/BI-Studio edits plus Phase 3 study edits; see Check 5).  
**`Report/main.tex` Integrity:** Untouched — `mtime = 2026-11-20T21:55:42.9621643+05:30`, `SHA256 = 43D5D75F45CC5B73E72F857614CF86B1805E79FC3BA88606C232A8D4FB07C06C`.

---

## Executive Verdict Summary

| # | Audit Check | Verdict | Summary |
| :---: | :--- | :---: | :--- |
| 1 | `raw_outputs.jsonl` completeness & `run_manifest.json` reconciliation | **PASS** | Exactly `504/504` unique valid records, `0` malformed, `0` missing/duplicate combos, `0` errors, exact match to `run_manifest.json` and `protocol_config.json`. |
| 2 | Isolated recomputation & cross-check vs `metrics_summary.json`, `RESULTS_TABLES.md`, reports | **PASS / ISSUE** | Byte-for-byte **EXACT MATCH** on both regenerated `metrics_summary.json` and `RESULTS_TABLES.md`. Found **4 minor prose/precision/proxy issues** in narrative reports (`26,596.0` vs `26,886.7 ms`, `p = 0.000` vs `< 0.001`, `"doubling"` vs `1.90×`, `FP_baseline_lost = 4` proxy granularity). |
| 3 | Latency units, extremes, timestamp gaps & sensitivity analysis | **PASS / ISSUE** | Units confirmed (`ms`, `time.perf_counter()`), `0` negative values. **1 host-sleep-inflated record** (`test__test_14__B__s42`: `7,239,520.96 ms`) + **1 clean overnight pause** (`29,920.3 s`, excluded from record timing). Both ALL and sensitivity-excluded stats reported below; raw record preserved untouched. |
| 4 | Reconciliation of `565 passed, 1 failed` vs `585 passed, 0 failed` | **PASS / ISSUE** | Arithmetic reconciled (`566 + 19 new tests = 585`). However, `backend/app/rag/verify.py` was edited **mid-run** (`03:35:09`) while `phase3_pytest_final.log` (`03:36:19`) was executing; post-edit `19 passed` run was **not saved to a log file**, and the full 585-test suite was **not re-run cleanly after `03:35:09`**. |
| 5 | Frozen hashes, CSV hashes, code revision & artifact SHA-256 inventory | **PASS / ISSUE** | `5/5` frozen files and `8/8` dataset CSVs **PASS**. Issue: `run_manifest.json` omits git `HEAD`, dirty-tree indicator, and script/patch SHA-256s; recorded here for traceability. |
| 6 | Consistent labeling of pilot scope, unrun models & limitations | **PASS / ISSUE** | `RESULTS_AND_ERROR_ANALYSIS.md` and `DATAMENTOR_RESEARCH_PAPER_REVISED.md` contain **10/10** required disclosures. `RESULTS_TABLES.md` header omits 4 disclosures (`HashingVectorizer`, `InMemoryVectorStore`, absent dual human annotators/κ, absent `guidelines/*.pdf`) and omits a footnote on the Config `B` sleep outlier. |

---

## Check 1 — `raw_outputs.jsonl` Integrity & `run_manifest.json` Reconciliation

**Verdict: `PASS`**

- **File:** [raw_outputs.jsonl](results/raw_outputs.jsonl) (`7,034,591 bytes`, `SHA256 = ac1e73cc1c1a9fc3139b019e9bb2bb3c99c417182930b00be72f0081fa9d83e0`)
- **Manifest:** [run_manifest.json](results/run_manifest.json) (`1,880 bytes`)
- **Exact Counts Verified:**
  - Total lines = `504`; non-empty = `504`; JSON-parsed = `504`; **malformed = `0`**.
  - Unique `call_id`s = `504`; **duplicates = `0`**.
  - Expected Cartesian grid (`36` questions × `7` configs × `2` seeds) = `504`; actual unique = `504`; **missing = `0`**, **extra = `0`**, **duplicate combos = `0`**.
  - `status`: `{"ok": 504}`; non-null `error`: `0`; empty `draft_answer`: `0`; empty `final_answer`: `0`.
  - `split`: `{"test": 504}`; all `504` records contain both `draft_verdicts` and `final_verdicts`.
  - Model consistency: `504/504` match `("llama3.2:latest", "a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72")`.
  - Manifest reconciliation: `total_planned_calls = 504`, `configs == protocol_config.configs` (`True`), `seeds == protocol_config.seeds` (`True`), `output_file = results\raw_outputs.jsonl`, `completed_at_utc = 2026-12-27T10:47:18.694903+00:00` (raw record timestamps span `2026-12-26T22:08:01.215985+00:00` to `2026-12-27T10:46:49.196029+00:00`).

**Recommended correction:** None for `raw_outputs.jsonl`. (Optional metadata enhancement for future runs: embed git SHA, patch SHA-256, and script SHA-256s in `run_manifest.json`; see Check 5.)

---

## Check 2 — Independent Recomputation & Report Cross-Check

**Verdict: `PASS` (recomputation byte-for-byte exact) / `ISSUE` (4 minor narrative/precision/proxy discrepancies)**

Re-ran the checked-in script [compute_metrics.py](scripts/compute_metrics.py) unchanged against [raw_outputs.jsonl](results/raw_outputs.jsonl) and [questions_test.jsonl](data/questions_test.jsonl) into the isolated scratch directory (exit `0`, `1m50s`):

| File | Original SHA-256 (prefix) | Recomputed SHA-256 (prefix) | Result |
| :--- | :--- | :--- | :---: |
| [metrics_summary.json](results/metrics_summary.json) | `f87bff13901d27d6` | `f87bff13901d27d6` | **EXACT_MATCH** |
| [RESULTS_TABLES.md](results/RESULTS_TABLES.md) | `3c054f1b78dd01d4` | `3c054f1b78dd01d4` | **EXACT_MATCH** |

Spot-checked narrative metrics reproduced identically:
- `B_src` calls with ≥1 `raw_okf_markdown` chunk: `52/72` (matches report).
- Config `D` calls clipped by `char_budget=6000`: `40/72` (matches report).
- Config `E` `exception_omission` verdicts inside repaired calls: `106` (matches report).
- `exc_high_cardinality_and_imbalance` triggered on `test_synth_imbalance_leakage` (`max_cat = 4`): `8/12` (matches report).
- Token totals: `A=17,726`, `B=79,509`, `B_matched=131,833`, `B_src=76,544`, `C=70,228`, `D=108,626`, `E=211,800` (`E` vs `D` = `+95.0%`, matches report).
- `CG_syntactic`: `1.000` across `B..E` (`172/172`, `193/193`, `190/190`, `178/178`, `188/188`, `194/194`).

### Mismatches / Precision Issues Found in Narrative Reports

| ID | Affected File(s) | Reported Text | Verified Evidence | Recommended Correction |
| :--- | :--- | :--- | :--- | :--- |
| **2.1** | [RESULTS_AND_ERROR_ANALYSIS.md](RESULTS_AND_ERROR_ANALYSIS.md) (Deviations Log); [DATAMENTOR_RESEARCH_PAPER_REVISED.md](DATAMENTOR_RESEARCH_PAPER_REVISED.md) (Table 3 footnote) | Config `B` p95 excluding `test__test_14__B__s42`: `26,596.0 ms` | Linear interpolation matching `compute_metrics.py` (`(n-1)*0.95`) gives **`26,886.7 ms`**. (`26,596.0 ms` came from nearest-rank indexing `int(0.95*(n-1))`.) | Replace `26,596.0 ms` with `26,886.7 ms` (or explicitly state nearest-rank formula if kept). |
| **2.2** | [RESULTS_TABLES.md](results/RESULTS_TABLES.md), [RESULTS_AND_ERROR_ANALYSIS.md](RESULTS_AND_ERROR_ANALYSIS.md), [DATAMENTOR_RESEARCH_PAPER_REVISED.md](DATAMENTOR_RESEARCH_PAPER_REVISED.md) | `p = 0.0` / `p = 0.000` for bootstrap tests with `0/2000` resamples crossing zero | With `B = 2,000` finite bootstrap draws (and only `K = 6` clusters), exact zero is an artifact of rounding `0/2000`. | Report **`p < 0.001`** (with Monte Carlo note `0/2,000` draws crossed zero, minimum granularity `1/(B+1) ≈ 0.0005`, and discrete `K = 6` cluster caveat). |
| **2.3** | [DATAMENTOR_RESEARCH_PAPER_REVISED.md](DATAMENTOR_RESEARCH_PAPER_REVISED.md) (Abstract & §6) | `"doubling median latency (16.5s → 31.4s)"` | Exact ratio is `31,431.175 / 16,540.545 =` **`1.90×`** (note `RESULTS_AND_ERROR_ANALYSIS.md` accurately writes `"nearly doubling"`). | Change `"doubling"` to `"nearly doubling (1.90×)"`. |
| **2.4** | [RESULTS_AND_ERROR_ANALYSIS.md](RESULTS_AND_ERROR_ANALYSIS.md), [DATAMENTOR_RESEARCH_PAPER_REVISED.md](DATAMENTOR_RESEARCH_PAPER_REVISED.md) | `"dropping 4 baseline mentions"` (`FP_baseline_lost = 4`) | In [questions_test.jsonl](data/questions_test.jsonl), `test_24.valid_derived_baselines` includes denominator `'1000'` (`['0.98', '98%', '980', '1000']`) and `test_19` includes `'98%'` (`['0.98', '98%', '980']`). Two of the 4 hits (`test__test_24__E__s42/s123`) were loss of **`"1000"`** (also misflagged by `_SCORE = \d{4,}`), while the other two (`test__test_19__E__s42/s123`) were loss of **`"98%"`** in a refusal phrase. | Clarify `FP_baseline_lost = 4` breaks down into `2` denominator-string drops (`"1000"`, `test_24`) and `2` `"98%"` mentions (`test_19`). |

---

## Check 3 — Latency & Timestamp Gap Audit

**Verdict: `PASS` (raw records intact, units verified) / `ISSUE` (1 host-sleep-inflated record)**

- **Units:** Confirmed **milliseconds** (`(time.perf_counter() - t0) * 1000.0` in [run_pilot_study.py](scripts/run_pilot_study.py)).
- **Sanity:** `0` negative latencies; `max(total - (ret + gen + rep)) = 35.83 ms`, median overhead `4.39 ms`.
- **Inter-record Timestamp Gaps > 120 s (exactly `2` across the entire file):**
  1. **Overnight planned pause (`29,920.3 s` ≈ 8h 18m 40s):** `test__test_05__C__s123` (`2026-12-26T22:23:44.504264+00:00`, `tot = 11.2 s`) → `test__test_05__D__s42` (`2026-12-27T06:42:24.790107+00:00`). Cleanly stopped between records — **did NOT contaminate any latency measurement**.
  2. **Mid-call host sleep/suspend (`7,239.5 s` ≈ 2h 0m 39.5s):** `test__test_14__B__s42` (`2026-12-27T07:13:36.434667+00:00`, `ret = 2.12 ms`, **`gen = 7,239,514.98 ms`**, `rep = 0.0 ms`, **`tot = 7,239,520.96 ms`**) → `test__test_14__B__s123` (`2026-12-27T09:14:15.955892+00:00`). **DID inflate `test__test_14__B__s42`** because the monotonic timer elapsed across host suspend/sleep on Windows.
- **Top 5 Extreme `latency_ms_total` Records:**
  1. `test__test_14__B__s42` (`B`, `2026-12-27T07:13:36Z`): **`7,239,520.96 ms`** (`gen=7,239,514.98 ms`) — *host-sleep outlier (preserved verbatim)*
  2. `test__test_18__E__s42` (`E`, `2026-12-27T09:33:36Z`): `86,128.86 ms` (`gen=26,706.83`, `rep=59,387.07`)
  3. `test__test_16__E__s42` (`E`, `2026-12-27T09:23:52Z`): `73,424.19 ms` (`gen=27,177.60`, `rep=46,219.57`)
  4. `test__test_10__E__s42` (`E`, `2026-12-27T07:02:10Z`): `72,252.27 ms` (`gen=19,577.41`, `rep=52,633.80`)
  5. `test__test_19__E__s42` (`E`, `2026-12-27T09:38:12Z`): `69,739.29 ms` (`gen=17,138.46`, `rep=52,577.56`)
- **All-Records vs Sensitivity-Excluded (`> 120,000 ms`, `1` record excluded) Summary:**

| Config | n (All) | Excl | Median ALL (ms) | Mean ALL (ms) | p95 ALL (ms) | Max ALL (ms) | Median EXCL (ms) | Mean EXCL (ms) | p95 EXCL (ms) | Max EXCL (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **A** | 72 | 0 | 4,828.2 | 6,707.9 | 14,941.8 | 18,315.2 | 4,828.2 | 6,707.9 | 14,941.8 | 18,315.2 |
| **B** | 72 | **1** | **15,179.1** | **115,947.4** | **27,675.3** | **7,239,521.0** | **15,054.2** | **15,615.4** | **26,886.7** | **34,558.1** |
| **B_matched** | 72 | 0 | 14,353.9 | 16,013.5 | 30,875.9 | 40,707.5 | 14,353.9 | 16,013.5 | 30,875.9 | 40,707.5 |
| **B_src** | 72 | 0 | 14,469.1 | 14,509.1 | 26,230.8 | 28,613.7 | 14,469.1 | 14,509.1 | 26,230.8 | 28,613.7 |
| **C** | 72 | 0 | 12,633.0 | 12,839.1 | 21,854.9 | 33,389.2 | 12,633.0 | 12,839.1 | 21,854.9 | 33,389.2 |
| **D** | 72 | 0 | 16,540.5 | 17,929.6 | 34,167.0 | 41,168.1 | 16,540.5 | 17,929.6 | 34,167.0 | 41,168.1 |
| **E** | 72 | 0 | 31,431.2 | 33,389.0 | 67,836.6 | 86,128.9 | 31,431.2 | 33,389.0 | 67,836.6 | 86,128.9 |

*Raw observation `test__test_14__B__s42` was NOT deleted or overwritten.*

**Recommended correction:** Add the Config `B` sleep-outlier footnote directly in `RESULTS_TABLES.md`, and fix `26,596.0 ms` → `26,886.7 ms` in the two narrative markdown files.

---

## Check 4 — Test-Count Reconciliation (`565 passed, 1 failed` vs `585 passed, 0 failed`)

**Verdict: `PASS` (counts reconciled) / `ISSUE` (mid-run edit & missing log for final 19-test recheck)**

All four preserved pytest logs come from `.\.venv\Scripts\python.exe -m pytest tests --tb=short -q` (run from `backend/` on `HEAD ed5c729bc713400d0c6e711b0c36e829c1e07ae1` + uncommitted working-tree edits):

| Stage | Log File | Result | Total Tests | Timestamp / Notes |
| :--- | :--- | :--- | :---: | :--- |
| Pre-Phase-3 baseline | [backend_pytest_tests.log](audit_evidence/raw_logs/backend_pytest_tests.log) | `1 failed, 565 passed, 2 warnings in 174.35s` | **566** | Failed `tests/rag/test_dossier.py::test_a_dossier_is_plain_text_without_decoration` (2 em-dashes in `fairness_and_evaluation_traps.md`). |
| Phase 3 Run 1 | [phase3_pytest.log](results/phase3_pytest.log) | `2 failed, 583 passed, 2 warnings in 212.73s` | **585** (`566 + 19`) | Added **19** tests in `backend/tests/rag/test_study_verification.py`. Em-dash test now **passed**; failed `test_pipeline.py:273` (`okf_context()` default) and `test_study_verification.py:78` (negated metric fallback). |
| Phase 3 Targeted Recheck | [phase3_pytest_recheck.log](results/phase3_pytest_recheck.log) | `125 passed in 13.87s` | 125 (subset) | Ran `test_pipeline.py`, `test_study_verification.py`, `test_dossier.py`, `test_okf_rag.py` after fixes (`03:32:47+05:30`). |
| Phase 3 Final Full Run | [phase3_pytest_final.log](results/phase3_pytest_final.log) | **`585 passed, 2 warnings in 194.86s`** | **585** | Finished `03:36:19+05:30` (started ~`03:33:04+05:30`). |

**Real QA Finding (`ISSUE` / `NOT VERIFIABLE` on full-suite post-edit log):**
- `backend/app/rag/verify.py` has `mtime = 2026-12-27T03:35:09+05:30` — i.e., the 1-line dev-only tightening of `exc_imbalance_accuracy_paradox` markers in `_exception_covered()` occurred **while** `phase3_pytest_final.log` (`03:33:04 → 03:36:19`) was already running! (Because Python imports `verify.py` once at test collection/first import, `phase3_pytest_final.log` likely tested the pre-`03:35:09` version of that 1 line.)
- The subsequent `pytest tests\rag\test_study_verification.py` (`19 passed in 0.67s`) reported in chat was **not redirected to a `.log` file**, and the full 585-test suite was **not re-run after `03:35:09`**.
- **All other 5 edited source files** (`chunker.py`, `schemas.py`, `ollama_provider.py`, `okf_engine.py`, `rerank.py`) and `test_study_verification.py` have `mtime ≤ 03:32:21`, strictly **before** `phase3_pytest_final.log` began.

**Recommended correction:** Re-run `.\.venv\Scripts\python.exe -m pytest tests --tb=short -q` once cleanly (saving to a new log, e.g., `results/phase3_pytest_post_qa.log`) without altering any source files, so a single immutable post-edit 585-test log covers the exact `verify.py` executed by the pilot study.

---

## Check 5 — Frozen Hashes, Dataset Fingerprints, Code Revision & Artifact SHA-256 Inventory

**Verdict: `PASS` (all frozen & CSV hashes match) / `ISSUE` (`run_manifest.json` omits git SHA/script hashes; dirty tree)**

- **Git `HEAD`:** `ed5c729bc713400d0c6e711b0c36e829c1e07ae1` (working tree dirty: prior uncommitted upgrade/BI-Studio edits + Phase 3 study edits; captured in [phase3_changes.patch](audit_evidence/phase3_changes.patch) and [phase3_study_files.patch](audit_evidence/phase3_study_files.patch)).
- **`protocol/frozen_hashes.json` Verification (`5/5 PASS`):**
  - `PASS` `protocol/FROZEN_PROTOCOL.md`: `f381439b00c7ac6adf7808972197e431d85973e70561dc28ed713ff01a48f5ee`
  - `PASS` `protocol/protocol_config.json`: `b5e33826929c0046dcef7c6d3a62cf87b09a2d08951e2a1ee6695e4b812a3203`
  - `PASS` `data/dataset_manifest.json`: `9a028ac13e62d0fd09ebc90fd5e6e8f76ad9ddd123fe17a2af580a9fd362c34e`
  - `PASS` `data/questions_dev.jsonl`: `c359c4a042bc8c6370038f4a7371bed88ad005a11219e0478e9148b5a403cf80`
  - `PASS` `data/questions_test.jsonl`: `27646d0a1deb6fbd53eefef71c64df92b4bb0e9b7057ff01ce0bb66b5db793a0`
- **Dataset CSV Fingerprints vs `dataset_manifest.json` (`8/8 PASS`):**
  - `PASS` `dev_synth_missing_imbalance.csv`: `6db03fe41234091ed4698a3b65dc7c8e668313fc76baeaec38b63f9df15fea23`
  - `PASS` `dev_synth_regression_skew.csv`: `dd8ce6d4ca18c743bda75dcaf1813ae863cf293272564d73714c31ac6c224eab`
  - `PASS` `test_skl_breast_cancer.csv`: `31d9ef5e091619aa2e970163522bffa9fbd9c173cd3ba0da1dbd0f8ab7900616`
  - `PASS` `test_skl_diabetes.csv`: `628ac10ad7a59a6d9929771095fd50c2e27084b1104a2ea53683b0273f6bf13b`
  - `PASS` `test_skl_wine.csv`: `2cce9d95d7d95165a591b84741d15d3300f6862a135a28e3601249d42f303056`
  - `PASS` `test_synth_imbalance_leakage.csv`: `9d57015759237b07face253d097106b4c85098696a65de0aa7eec19131c7cf43`
  - `PASS` `test_synth_temporal_missing_dup.csv`: `78d8e84d1df59c663bab93b1057148268e526c88b1cb38098a160b286410bdc2`
  - `PASS` `test_synth_skew_hc_outliers.csv`: `043267257da6d4d9a6c20d5bca15e31220c7a6371afd01d73897f4b01b267083`
- **SHA-256 Inventory (Scripts, Outputs, Logs, Reports):**

| Path (under `Project/study/`) | Bytes | SHA-256 |
| :--- | ---: | :--- |
| `scripts/generate_study_datasets.py` | 9,922 | `6fee4053307fd20ba44b37a7270e0277667900209016d1010e8d1d49665590d3` |
| `scripts/run_pilot_study.py` | 31,879 | `fa1c5ab1dde1d865d19e4ffa5fc0770f32093806450e03b6cca4b26468e9f5c3` |
| `scripts/compute_metrics.py` | 26,327 | `6d76d1ac05e17da0195e759b11b955cf46a04090311956dd85a44391c0c7ae97` |
| `results/raw_outputs.jsonl` | 7,034,591 | `ac1e73cc1c1a9fc3139b019e9bb2bb3c99c417182930b00be72f0081fa9d83e0` |
| `results/raw_outputs_dev.jsonl` | 127,109 | `aee85053877d94d69cad9cc6ccf20d5c53531cbe519a47c7cd30a40716bc5fc5` |
| `results/run_manifest.json` | 1,880 | `be939072d41c09b426499f72274fea37ae16428b9f8efb64ffccb431cbe48d49` |
| `results/metrics_summary.json` | 225,110 | `f87bff13901d27d66f5b9abf986980b7d31ddaadf00b1878a7e11290c5f0ceb8` |
| `results/RESULTS_TABLES.md` | 10,335 | `3c054f1b78dd01d48974a0d0f859aad7174114698285d6f52d5d3439ac206fe2` |
| `results/phase3_pytest.log` | 5,676 | `b9d63a9d8e02a9bd3da3ca1daaae877eca166cf2c84a056376f2d9f633c6111b` |
| `results/phase3_pytest_recheck.log` | 370 | `8f6c5531ab60941faff1f3e8940f72eb081fee16aed0ca4dee33767f7ff2ace5` |
| `results/phase3_pytest_final.log` | 3,304 | `290ed999ba2f98f77bfe77fdda7b368a11b91ea86d811b5216a3bc627a0eaac6` |
| `audit_evidence/raw_logs/backend_pytest_tests.log` | 3,152 | `4c31b11222f856ab5f6e6d8c08a49527f8ff7ea63171217f24ae53b160231f20` |
| `audit_evidence/phase3_changes.patch` | 153,750 | `ac931cee71e4d160dfe06d93add32c2ca2437ab78f4bac835f0e52a33e18fcd7` |
| `audit_evidence/phase3_study_files.patch` | 89,886 | `c350dc75227a42b60781f9dd2875ada64ec08876691799b891f967dd4e231abe` |
| `audit_evidence/audit_report.md` | 9,276 | `de31bffeaca81c14b43eba0fc0fe3a3b6e3d00cff9c5c7dd32245253a83a1292` |
| `audit_evidence/hardware_software_env.json` | 2,660 | `9e6e0c09d1639cc98fe47e326f3db65273616ed6cf821a5ca195ceddabd05613` |
| `audit_evidence/reproduce_100k_profiling_benchmark.py` | 4,605 | `1e556993a3eed6e725acdcf087f552753029ec888c6ab431765358ea1f53b892` |
| `RESULTS_AND_ERROR_ANALYSIS.md` | 18,628 | `b7459b6f06f4db7e3fe49bb035cfee58dedcec2a455018bfd78a6e05cfcb2358` |
| `DATAMENTOR_RESEARCH_PAPER_REVISED.md` | 22,127 | `2f39e505cf11f421de4ced49b1a82722293c88cec2a7f5a3e19af32955f3e0b6` |
| `REPRODUCE_COMMANDS.md` | 3,820 | `cd414fbd699b5f37c813f84e79639383f96eae05c1b4d0c2bec2659b96509664` |

**Recommended correction:** Commit the study state cleanly (or tag an archive commit) if freezing for paper submission, and update `run_pilot_study.py` for future runs to embed `git_head`, `git_dirty`, and SHA-256 of study scripts inside `run_manifest.json`.

---

## Check 6 — Unrun Components & Limitation Labeling Consistency

**Verdict: `PASS` (`RESULTS_AND_ERROR_ANALYSIS.md`, `DATAMENTOR_RESEARCH_PAPER_REVISED.md`, `run_manifest.json`) / `ISSUE` (`RESULTS_TABLES.md` standalone header)**

| Required Disclosure | `RESULTS_TABLES.md` | `RESULTS_AND_ERROR_ANALYSIS.md` | `DATAMENTOR_RESEARCH_PAPER_REVISED.md` | `run_manifest.json` |
| :--- | :---: | :---: | :---: | :---: |
| Pilot scope (`PILOT_BENCHMARK_NOT_FULL_20_DATASET_STUDY`) | PASS | PASS | PASS | PASS |
| Single model (`llama3.2:latest`, 3.2B Q4_K_M) | PASS | PASS | PASS | PASS |
| Hashing fallback (`HashingVectorizer`, `is_semantic=false`) | **ISSUE** (says `lexical-hybrid fallback`, omits `HashingVectorizer`) | PASS | PASS | PASS |
| In-memory vector store (`InMemoryVectorStore`) | **ISSUE** (omitted) | PASS | PASS | PASS |
| Unavailable `qwen2.5:7b` (`UNRUN`) | PASS | PASS | PASS | PASS |
| Unavailable `cloud_model` (`LLM_API_KEY` empty, `UNRUN`) | PASS | PASS | PASS | PASS |
| Absent dual human annotators / no κ | **ISSUE** (omitted) | PASS | PASS | N/A (runtime manifest) |
| Absent `guidelines/*.pdf` placeholder metadata | **ISSUE** (omitted) | PASS | PASS | N/A (runtime manifest) |
| Separate engineering benchmark label (`ENGINEERING_ONLY_NOT_RAG_EVIDENCE`) | N/A (RAG tables only) | PASS | PASS | N/A |
| Host-sleep latency outlier footnote (`test__test_14__B__s42`) | **ISSUE** (not noted under Table 2) | PASS (p95 typo: see 2.1) | PASS (p95 typo: see 2.1) | N/A |

**Recommended correction:** Add a concise 4-line limitations/outlier footer to the Markdown template inside `compute_metrics.py` if regenerating `RESULTS_TABLES.md` for standalone distribution (keeping current frozen `results/RESULTS_TABLES.md` preserved unless versioned).

---

## Items Explicitly Marked `NOT VERIFIABLE` from Current Repository Artifacts
- **Clean full-suite pytest verification of the post-`03:35:09` 1-line edit in `backend/app/rag/verify.py`** (no saved log after `03:35:09`; see Check 4).
- **Guideline PDF source citations** (`guidelines/ml_architecture_guide.pdf`, `guidelines/data_cleaning_guide.pdf`, `guidelines/imbalanced_learning_manual.pdf`) — absent from the repository.
- **True human-judged verifier false-negative rate & inter-annotator agreement (κ)** — unavailable; automated regex `FN_audit_lower_bound = 0` is strictly a lower bound.
- **Generalization to `qwen2.5:7b`, cloud LLMs, dense `all-MiniLM-L6-v2`, Qdrant, and full 20-dataset / 120-question target** — `UNRUN`.
