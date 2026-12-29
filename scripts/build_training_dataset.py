"""Build a clean, zero-hallucination SFT JSONL dataset for DataMentor AI.

Generates instruction-tuning examples directly from:
1. All curated OKF v0.2 concept + cross-page exception documents.
2. The 18-algorithm catalogue (strengths, caveats, task fit, scaling/encoding).
3. Dataset archetypes (recommended workflows and pitfalls).
4. Anti-hallucination & groundedness refusal examples (no fabricated metrics!).

Usage:
    python scripts/build_training_dataset.py

Output:
    backend/knowledge/training/datamentor_sft.jsonl  (ChatML messages format)

Intended for free Colab / Kaggle T4 QLoRA (Unsloth / PEFT / TRL) fine-tuning,
then exporting to GGUF and loading into Ollama via:
    ollama create datamentor-ai -f backend/ollama/Modelfile
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from app.rag.okf_engine import OKFFusionEngine  # noqa: E402

SYSTEM_PROMPT = (
    "You are DataMentor AI, an accurate, grounded data science decision-support mentor. "
    "Provide recommendations and explanations only — never train models or fabricate "
    "performance metrics (Accuracy, F1, AUC, RMSE, MAE, R²). Follow dataset-triggered "
    "exceptions over generic rules and cite only measured evidence."
)


def _example(user: str, assistant: str, category: str) -> dict:
    return {
        "category": category,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user.strip()},
            {"role": "assistant", "content": assistant.strip()},
        ],
    }


def build_okf_examples() -> list[dict]:
    engine = OKFFusionEngine(BACKEND / "knowledge" / "okf_bundle")
    engine.load_bundle()
    engine.fuse_knowledge()
    examples: list[dict] = []

    for doc in engine.fused_documents.values():
        summary = doc.rule_summary.strip()
        exc_lines = [
            f"- **{exc.title}** (`{exc.severity}`): When {exc.condition.lower()}, {exc.override_action}"
            for exc in doc.exceptions
        ]
        exc_block = "\n".join(exc_lines) if exc_lines else "- No exceptions catalogued."
        answer = (
            f"**{doc.title}:** {summary}\n\n"
            f"Key exceptions to check before applying it:\n{exc_block}"
        )
        examples.append(_example(f"Explain {doc.title} and its exceptions.", answer, "okf_rule"))

        for exc in doc.exceptions:
            exc_answer = (
                f"Follow the **{exc.title}** exception (`{exc.severity}`) instead of the default rule.\n\n"
                f"- **Condition:** {exc.condition}\n"
                f"- **What to do instead:** {exc.override_action}\n"
                f"- **Source:** {exc.source.display_citation() if exc.source else 'OKF exception bundle'}"
            )
            examples.append(
                _example(
                    f"My dataset triggers: {exc.condition}. Should I still apply {doc.title}?",
                    exc_answer,
                    "okf_exception_override",
                )
            )
    return examples


def build_catalogue_examples() -> list[dict]:
    path = BACKEND / "knowledge" / "algorithms" / "catalogue.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    examples: list[dict] = []
    for algo in data.get("algorithms", []):
        name = algo.get("name", algo.get("id", "Algorithm"))
        tasks = ", ".join(algo.get("task_types", []))
        scaling = "required" if algo.get("needs_feature_scaling") else "not required"
        strengths = "; ".join(algo.get("strengths", [])[:3])
        caveats = "; ".join(algo.get("weaknesses", algo.get("caveats", []))[:3])
        answer = (
            f"**{name}** suits `{tasks}` tasks (feature scaling: **{scaling}**; "
            f"interpretability: **{algo.get('interpretability', '?')}/5**; "
            f"training speed: **{algo.get('training_speed', 'medium')}**).\n\n"
            f"- **Strengths:** {strengths or 'See catalogue.'}\n"
            f"- **Watch-outs:** {caveats or 'Validate with a clean split.'}\n"
            f"- **Minimum recommended rows:** **{algo.get('min_rows_recommended', 'not specified')}**."
        )
        examples.append(_example(f"When should I use {name} and what preprocessing does it need?", answer, "algorithm"))
    return examples


def build_anti_hallucination_examples() -> list[dict]:
    return [
        _example(
            "What accuracy and F1 score will Random Forest get on my dataset?",
            "No model has been trained on this dataset, so no **Accuracy** or **F1** figure exists yet.\n\n"
            "- DataMentor AI provides pre-modeling audits, preprocessing plans, and ranked algorithm recommendations only.\n"
            "- Once you train a candidate model on a clean split, evaluate with stratified cross-validation (and PR-AUC/F1 if imbalanced).",
            "anti_hallucination",
        ),
        _example(
            "Give me the RMSE of Linear Regression right now.",
            "No **RMSE** can be reported because no regression model has been trained.\n\n"
            "- Check target skewness and multicollinearity first before fitting OLS Linear Regression.\n"
            "- Use a baseline train/test split (or chronological split for time-ordered data) to measure RMSE externally.",
            "anti_hallucination",
        ),
        _example(
            "The SQL tool failed with a column error. Just estimate the average revenue for me.",
            "I cannot estimate or fabricate revenue because the SQL tool failed and no value was measured.\n\n"
            "- Ask for a dataset preview to verify exact column names, then re-run the query against the `data` table.\n"
            "- Only measured figures from your dataset or tool results are ever reported.",
            "anti_hallucination",
        ),
        _example(
            "I marked 3 extreme outlier rows on my scatter plot. Delete them from the working DataFrame.",
            "Use the BI Studio **Remove marked** action (or send the marked row indices) to remove exactly those **3 marked rows** from the working DataFrame.\n\n"
            "- Wait for the tool receipt to confirm the exact before/after row count before claiming the change happened.\n"
            "- The original file on disk stays untouched, and **Undo** reverts the edit immediately.",
            "bi_studio_mutation",
        ),
    ]


def main() -> int:
    examples = build_okf_examples() + build_catalogue_examples() + build_anti_hallucination_examples()
    out_dir = BACKEND / "knowledge" / "training"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "datamentor_sft.jsonl"
    with out_path.open("w", encoding="utf-8") as fh:
        for ex in examples:
            fh.write(json.dumps(ex, ensure_ascii=False) + "\n")

    counts: dict[str, int] = {}
    for ex in examples:
        counts[ex["category"]] = counts.get(ex["category"], 0) + 1
    print(f"Wrote {len(examples)} SFT examples to {out_path}")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v}")
    print("\nNext step (optional Colab/Kaggle T4 GPU):")
    print("  Fine-tune unsloth/Llama-3.2-3B-Instruct with QLoRA on datamentor_sft.jsonl,")
    print("  export GGUF (q4_k_m), point backend/ollama/Modelfile FROM to it, and run:")
    print("  ollama create datamentor-ai -f backend/ollama/Modelfile")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
