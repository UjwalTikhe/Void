# Exact Reproduction Commands — DataMentor AI Empirical Pilot Study

All commands assume Windows PowerShell 5.1 starting from `d:\Capstone\Datamentor-AI\Project`.
Do **not** edit `Report/main.tex` to reproduce the study.

## 1. Environment & Versions Check

```powershell
cd d:\Capstone\Datamentor-AI\Project\backend
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip list
node --version
npm --version
```

## 2. Separate Engineering Benchmark (`100k × 20` Profiling) — NOT RAG Evidence

> **Label:** `ENGINEERING_ONLY_NOT_RAG_EVIDENCE`. Uses synthetic NumPy seed `42` (`100,000 × 20` CSV). Backend and Desktop MUST run in separate processes because both expose an `app` package.

```powershell
cd d:\Capstone\Datamentor-AI\Project
.\backend\.venv\Scripts\python.exe study\audit_evidence\reproduce_100k_profiling_benchmark.py backend
.\desktop\.venv\Scripts\python.exe study\audit_evidence\reproduce_100k_profiling_benchmark.py desktop
```

## 3. Full Backend Test Suite (Phase 3 Verified)

Note: Run `pytest tests` (not bare `pytest` at `backend/` root, because `backend/smoke_test.py` makes live HTTP calls at import time).

```powershell
cd d:\Capstone\Datamentor-AI\Project\backend
.\.venv\Scripts\python.exe -m pytest tests --tb=short -q
```

Targeted Phase 3 unit test module:

```powershell
cd d:\Capstone\Datamentor-AI\Project\backend
.\.venv\Scripts\python.exe -m pytest tests\rag\test_study_verification.py -v
```

## 4. Verify Frozen Protocol & Dataset Integrity (SHA-256)

```powershell
cd d:\Capstone\Datamentor-AI\Project\study
@'
import hashlib, json
from pathlib import Path
frozen = json.loads(Path("protocol/frozen_hashes.json").read_text(encoding="utf-8"))
for rel, exp in frozen["sha256"].items():
    act = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
    assert act == exp, f"Mismatch: {rel}"
    print("OK:", rel)
'@ | ..\backend\.venv\Scripts\python.exe -
```

## 5. Regenerate Datasets (Optional — Already Frozen)

```powershell
cd d:\Capstone\Datamentor-AI\Project\study
..\backend\.venv\Scripts\python.exe scripts\generate_study_datasets.py
```

## 6. Start Ollama & Run Frozen Pilot Study (504 Calls, Resumable)

Ensure `llama3.2:latest` matches digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`.

```powershell
# Terminal 1 (keep running)
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" serve

# Terminal 2 — Dev smoke check (does not touch test set)
cd d:\Capstone\Datamentor-AI\Project\study
..\backend\.venv\Scripts\python.exe -u scripts\run_pilot_study.py --split dev --max-questions 2 --seeds 42

# Terminal 2 — Full frozen test pilot (36 questions x 7 configs x 2 seeds = 504 calls)
cd d:\Capstone\Datamentor-AI\Project\study
..\backend\.venv\Scripts\python.exe -u scripts\run_pilot_study.py --split test 2>&1 | Tee-Object -FilePath results\run_pilot_stdout.log
```

## 7. Compute All Metrics, CIs, LODO & Markdown Tables from Raw JSONL

```powershell
cd d:\Capstone\Datamentor-AI\Project\study
..\backend\.venv\Scripts\python.exe scripts\compute_metrics.py --input results\raw_outputs.jsonl --questions data\questions_test.jsonl --out-dir results
```

## 8. Unrun / Unavailable Components (Honest Disclosure)

- `qwen2.5:7b` — NOT pulled locally; install via `ollama pull qwen2.5:7b` to run a second model (never substitute `qwen2.5-coder-14b-abliterated:latest`).
- Cloud API (`openai`/`gemini`) — `LLM_API_KEY` blank in `backend/.env`.
- Dense embeddings (`all-MiniLM-L6-v2`) — `sentence-transformers` and `torch` not installed in `backend/.venv`; fallback is `HashingVectorizer(n_features=384, fallback_weight=0.15)`.
- Qdrant vector store — Docker daemon stopped; fallback is `InMemoryVectorStore`.
- Dual independent human ML annotators (κ) — unavailable; rubric metrics are programmatic/lexical proxies.
