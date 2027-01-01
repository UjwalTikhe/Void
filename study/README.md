# Pilot Study Artifacts

Frozen artifacts from the 504-run v1 pilot study. Run all commands from the repository root (PowerShell on Windows or bash on Linux/macOS with path separators adjusted).

## Structure

- `protocol/` - SHA-256 frozen protocol (`FROZEN_PROTOCOL.md`, `protocol_config.json`, `frozen_hashes.json`). Do not edit these files.
- `results/` - Raw outputs (`raw_outputs.jsonl`, `raw_outputs_dev.jsonl`), dataset dossiers (`dossiers/`), `metrics_summary.json`, `run_manifest.json`, `RESULTS_TABLES.md`, `analysis.md`, and `env.json`.
- `scripts/` - Runner (`run_pilot_study.py`), dataset generator (`generate_study_datasets.py`), metrics script (`compute_metrics.py`), and a standalone 100k x 20 profiling benchmark (`bench_profiling_100k.py`).

Note: `study/data/` was excluded in the initial release snapshot by the root `data/` ignore rule. The frozen SHA-256 values for `data/dataset_manifest.json`, `data/questions_dev.jsonl`, and `data/questions_test.jsonl` are preserved in `protocol/frozen_hashes.json`.

## Recomputing metrics

```powershell
cd study
python scripts\compute_metrics.py --input results\raw_outputs.jsonl --questions data\questions_test.jsonl --out-dir results
```

(Pass the path to your `questions_test.jsonl` if running outside the full dataset archive.)

## Running the pilot (Ollama)

With Ollama running and `llama3.2:latest` pulled (digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`):

```powershell
cd study
python -u scripts\run_pilot_study.py --split dev --max-questions 2 --seeds 42
python -u scripts\run_pilot_study.py --split test
```

## Standalone profiling benchmark (not RAG evidence)

Backend and desktop both expose a top-level `app` package, so run them in separate processes:

```powershell
python study\scripts\bench_profiling_100k.py backend
python study\scripts\bench_profiling_100k.py desktop
```

## Verifying protocol hashes

```powershell
cd study
python -c "import hashlib, json, pathlib; f = json.loads(pathlib.Path('protocol/frozen_hashes.json').read_text()); [print(('OK' if (pathlib.Path(k).exists() and hashlib.sha256(pathlib.Path(k).read_bytes()).hexdigest()==v) else 'MISSING_OR_MISMATCH'), k) for k, v in f['sha256'].items()]"
```

## Components not run in the v1 pilot

- Second local model (`qwen2.5:7b`) and cloud API (`openai` / `gemini`).
- Dense embeddings (`all-MiniLM-L6-v2`) and Qdrant (ran with BM25 + 384-feature hashing fallback and `InMemoryVectorStore`).
- Dual independent human ML annotators (rubric metrics are programmatic/lexical proxies).
