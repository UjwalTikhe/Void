# VOID — Fusing Data Rules into RAG & Checking Claims

**VOID** is a research framework for **pre-modeling machine learning assistants**—where no estimator has been trained or evaluated yet ($\mathcal{A} = \emptyset$). It pairs:

1. **Active Rule Fusion (`backend/app/rag/okf_engine.py`):** post-reranking Open Knowledge Format (OKF v0.2) exception expansion using strong Kleene three-valued logic (`true` / `false` / `unknown`).
2. **Deterministic Claim Checking (`backend/app/rag/verify.py`):** four-label provenance verification (`supported` / `unsupported` / `contradicted` / `unresolved`) with optional bounded repair and sentence trimming.

**DataMentor AI** (`backend/`, `frontend/`, `desktop/`) is the evaluation testbed implementing VOID.

**Live Demo (Web UI):** [https://datamentor-ai-gray.vercel.app](https://datamentor-ai-gray.vercel.app)

---

## Repository Layout

| Path | Contents |
| :--- | :--- |
| `backend/` | FastAPI service, dataset profiling, OKF rule engine, hybrid RAG, deterministic claim verifier, and `pytest` suite (`585` tests passing post-QA). |
| `frontend/` | React + TypeScript web interface. |
| `desktop/` | PyQt6 desktop application. |
| `datasets/synthetic/` | Synthetic sample datasets used for local development. |
| `scripts/`, `tools/` | Synthetic data generator, dataset builder, and asset utilities. |
| `study/protocol/` | Frozen SHA-256 pilot protocol and config (`v1` pilot). |
| `study/results/` | Raw `504`-record JSONL outputs, computed metrics, tables, and test logs. |
| `study/scripts/` | Pilot runner, metric computation, and figure scripts. |
| `study/audit_evidence/` | Standalone profiling logs and benchmark audit evidence. |
| `CITATION.cff`, `.zenodo.json` | Zenodo DOI citation metadata. |

---

## Quick Start

### 1. Run Backend Tests
```powershell
cd backend
python -m pip install -r requirements.txt
pytest
```

### 2. Run the Full App (Backend + Frontend)
Copy `.env.example` to `.env` (Ollama is default and requires no API key; `openai` and `gemini` are also supported in `backend/app/llm/factory.py`), then:
```powershell
.\start_dev.ps1
```
To launch the desktop app instead:
```powershell
.\run_desktop.ps1
```

### 3. Reproduce Pilot Metrics & Figures (No LLM Rerun Needed)
See `study/REPRODUCE_COMMANDS.md` for exact commands and frozen SHA-256 hashes.

---

## Completed Pilot Summary (Scope & Caveats)

- **Scale:** `504` completed runs (`6` held-out datasets: `3` real `scikit-learn` + `3` synthetic stress tests, `36` questions, `7` setups including matched-information controls, `2` seeds) on local Llama 3.2 (`3.2B`, `Q4_K_M`) with Okapi BM25 + `384`-feature hashing fallback.
- **Exception Recall:** `Raw Rules` fetched a rule chunk on `72.2%` of calls yet scored `28.3%` answer-level recall; `Fusion RAG` (RAG + OKF) raised trigger recall `0% → 95.7%` and answer recall `30.4% → 73.9%` (`Holm p < 0.001`).
- **Claim Checking:** Eliminated flagged unsupported numbers (`0/111` vs. `14/101`), **however** automated score-flag reduction was **not statistically significant** (`2/12 → 0/12`, `Holm p = 0.186`), single-team audit found only `4` genuine errors among `27` flagged drafts (`20` clear false alarms), and unselective repair raised median latency `1.90×` (`+95.0%` tokens, `17/72` trims).

---

## Citation & License

Released under the [MIT License](LICENSE). Citation metadata is provided in [`CITATION.cff`](CITATION.cff) and [`.zenodo.json`](.zenodo.json) for Zenodo archiving.
