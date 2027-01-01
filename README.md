# VOID

VOID is a framework for pre-modeling ML assistants (before any model is trained or scored). It combines two pieces:

- Post-reranking rule expansion (`backend/app/rag/okf_engine.py`) using Open Knowledge Format (OKF v0.2) rules evaluated with strong Kleene three-valued logic (`true`, `false`, `unknown`).
- Deterministic claim checking (`backend/app/rag/verify.py`) that labels statements as `supported`, `unsupported`, `contradicted`, or `unresolved`, with optional single-pass repair and sentence trimming.

The DataMentor AI app (`backend/`, `frontend/`, `desktop/`) serves as the testbed for running and evaluating the framework.

Live demo (web UI): [https://datamentor-ai-gray.vercel.app](https://datamentor-ai-gray.vercel.app)

## Layout

- `backend/` - FastAPI server, dataset profiling, hybrid RAG, OKF rule engine, claim verifier, and pytest suite.
- `frontend/` - React + TypeScript web client.
- `desktop/` - PyQt6 desktop client.
- `datasets/synthetic/` - Sample CSV datasets for local development.
- `scripts/` - Synthetic data generation, training-set builder, and logo asset script.
- `study/` - Frozen v1 pilot protocol (`protocol/`), 504-run outputs and summaries (`results/`), and runner/analysis scripts (`scripts/`).
- `CITATION.cff`, `.zenodo.json` - Citation metadata for the Zenodo archive.

## Running locally

Backend tests (point pytest at `tests` so `smoke_test.py` isn't collected):

```powershell
cd backend
python -m pip install -r requirements.txt
pytest tests
```

Full stack (copy `.env.example` to `.env` first; Ollama is the default backend, with optional `openai` and `gemini` providers in `backend/app/llm/factory.py`):

```powershell
.\start_dev.ps1
```

Desktop client only:

```powershell
.\run_desktop.ps1
```

Pilot reproduction steps are in [study/README.md](study/README.md).

## Pilot summary

The completed v1 pilot covers 504 runs across 6 held-out datasets (3 scikit-learn tables and 3 synthetic stress tests), 36 questions, 7 setups (including matched controls), and 2 seeds on local Llama 3.2 3.2B (`Q4_K_M`) with BM25 + 384-feature hashing retrieval.

- Raw rule retrieval pulled a rule chunk on 72.2% of calls but only reached 28.3% answer-level exception recall. Active rule fusion raised trigger recall from 0% to 95.7% and answer recall from 30.4% to 73.9% (Holm p < 0.001).
- Claim checking dropped flagged unsupported numbers from 14/101 to 0/111, though the score-flag reduction (2/12 to 0/12, Holm p = 0.186) was not statistically significant. Manual review found 4 genuine fabricated claims among 27 flagged drafts (20 were regex false alarms). Unselective repair nearly doubled median latency (1.90x, +95.0% tokens, 17/72 trimmed).

## License & citation

See [LICENSE](LICENSE) for terms (all rights reserved). Citation metadata is in [CITATION.cff](CITATION.cff) and [.zenodo.json](.zenodo.json).
