"""Compile a dataset's own profile and analysis into retrievable knowledge.

The dossiers are the dataset-specific half of the retrieval corpus: the handbook
says what a random forest is, these say what this file contains and what the
engines concluded about it. Everything here is copied from a stored profile or a
completed analysis, so a dossier can never claim more than the pipeline measured.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from app.rag.okf_engine import OKFFusionEngine
from app.rag.rerank import DatasetSignals

if TYPE_CHECKING:
    from app.db.repositories.analysis_repository import AnalysisResultModel
    from app.db.repositories.profile_repository import ColumnProfile, DatasetProfileModel

logger = logging.getLogger(__name__)

DOSSIER_ROOT = Path(__file__).resolve().parent.parent.parent / "knowledge" / "dataset_okf"

NO_MODEL_NOTE = (
    "No model has been trained on this dataset. These are recommendations with "
    "reasons, not measured results, so no accuracy or error figure exists yet."
)


def dossier_directory(project_id: str, dataset_id: str, root: Path | str | None = None) -> Path:
    """Where one dataset's dossiers live. Scoped per dataset so projects never mix."""
    base = Path(root) if root else DOSSIER_ROOT
    return base / str(project_id) / str(dataset_id)


def _pct(value: Any) -> str:
    return f"{float(value or 0.0):.1f}%"


def _num(value: Any) -> str:
    if value is None:
        return "not available"
    return f"{float(value):.4g}"


def _names(columns: list[ColumnProfile]) -> str:
    return ", ".join(column.name for column in columns) or "none"


def _of_type(columns: list[ColumnProfile], kind: str) -> list[ColumnProfile]:
    return [column for column in columns if column.inferred_semantic_type == kind]


class OKFDatasetCompiler:
    """Writes the six dossiers for one dataset from its profile and analysis."""

    def __init__(self, root: Path | str | None = None) -> None:
        self.root = Path(root) if root else DOSSIER_ROOT

    def compile(
        self,
        profile: DatasetProfileModel,
        analysis: AnalysisResultModel | None = None,
        *,
        project_id: str,
        filename: str = "",
    ) -> dict[str, Any]:
        directory = dossier_directory(project_id, profile.dataset_id, self.root)
        directory.mkdir(parents=True, exist_ok=True)

        completed = analysis if analysis is not None and analysis.status == "completed" else None
        documents = {
            "01_dataset_overview.md": self._overview(profile, filename),
            "02_data_quality.md": self._quality(profile, completed),
            "03_target_and_task.md": self._target(profile, completed),
            "04_preprocessing_plan.md": self._preprocessing(completed),
            "05_model_recommendations.md": self._recommendations(completed),
            "06_exceptions.md": self._exceptions(profile, completed),
        }

        written: list[str] = []
        for name, text in documents.items():
            path = directory / name
            try:
                path.write_text(text, encoding="utf-8")
            except OSError as exc:
                logger.error("Could not write dataset dossier %s: %s", path, exc)
                continue
            written.append(name)

        return {
            "project_id": project_id,
            "dataset_id": profile.dataset_id,
            "directory": str(directory),
            "dossiers": written,
        }

    def _overview(self, profile: DatasetProfileModel, filename: str) -> str:
        columns = profile.columns
        lines = [
            "# Dataset overview",
            f"File: {filename or profile.dataset_id}",
            f"{profile.row_count:,} rows and {profile.column_count} columns.",
            f"Missing cells: {_pct(profile.missing_cells_percentage)}. "
            f"Duplicate rows: {_pct(profile.duplicate_percentage)} ({profile.duplicate_rows:,}).",
            "",
            "## Column types",
        ]
        for kind in ("numerical", "categorical", "datetime", "boolean", "text", "id"):
            group = _of_type(columns, kind)
            lines.append(f"- {kind.capitalize()} ({len(group)}): {_names(group)}")

        lines.extend([
            "",
            "## Data dictionary",
            "| Column | Type | Missing | Unique | Examples |",
            "| --- | --- | --- | --- | --- |",
        ])
        for column in columns[:40]:
            examples = ", ".join(str(value) for value in column.sample_values[:3])
            lines.append(
                f"| {column.name} | {column.inferred_semantic_type} | "
                f"{_pct(column.missing_percentage)} | {column.unique_count:,} | {examples} |"
            )
        if len(columns) > 40:
            lines.append(f"{len(columns) - 40} further columns are in the profile.")
        return "\n".join(lines)

    def _quality(self, profile: DatasetProfileModel, analysis: AnalysisResultModel | None) -> str:
        lines = [
            "# Data quality",
            f"Missing cells: {_pct(profile.missing_cells_percentage)} of the table. "
            f"Duplicate rows: {_pct(profile.duplicate_percentage)}.",
        ]
        quality = (analysis.quality or {}) if analysis is not None else {}
        if quality.get("overall_score") is not None:
            lines.append(f"Quality score from the quality engine: {_num(quality['overall_score'])} out of 100.")

        problems = analysis.problems if analysis is not None else []
        lines.extend(["", "## Detected problems"])
        if problems:
            for problem in problems:
                lines.extend([
                    f"### {problem.title}",
                    f"Severity: {problem.severity}. Affects: {problem.affects}.",
                    problem.description,
                    f"Columns: {', '.join(problem.evidence_columns) or 'whole table'}",
                    "",
                ])
        else:
            lines.append(
                "No problem assessment is stored yet. Run the analysis to detect "
                "missingness, leakage, imbalance and fairness problems."
            )

        fairness = quality.get("fairness") or []
        if fairness:
            lines.extend(["", "## Fairness findings"])
            for finding in fairness:
                lines.append(
                    f"- {finding.get('attribute', '')} ({finding.get('finding_type', '')}): "
                    f"{finding.get('message', '')}"
                )
        sensitive = quality.get("sensitive_attributes") or []
        if sensitive:
            lines.extend(["", f"Sensitive attributes: {', '.join(sensitive)}."])
        return "\n".join(lines)

    def _target(self, profile: DatasetProfileModel, analysis: AnalysisResultModel | None) -> str:
        if analysis is None or not analysis.target_column:
            return "\n".join([
                "# Target and task",
                "No target column has been chosen yet, so no supervised task is defined.",
                "Until one is chosen this dataset supports exploration, clustering and profiling.",
            ])

        name = analysis.target_column
        problem = (analysis.problem_type or analysis.suggested_problem_type or "").replace("_", " ")
        chosen_by = "the user" if name != analysis.suggested_target else "target detection"
        lines = [
            "# Target and task",
            f"Target column: {name}",
            f"Problem type: {problem or 'not determined'}",
            f"Chosen by: {chosen_by}",
        ]
        if analysis.requirement:
            lines.append(f"Stated requirement: {analysis.requirement}")

        candidates = analysis.target_candidates or []
        if candidates:
            lines.extend(["", "## Why this target", "| Column | Task | Score | Reasons |", "| --- | --- | --- | --- |"])
            for candidate in candidates[:5]:
                reasons = "; ".join(candidate.reasons)
                lines.append(
                    f"| {candidate.column} | {candidate.problem_type.replace('_', ' ')} | "
                    f"{_num(candidate.score)} | {reasons} |"
                )

        column = next((c for c in profile.columns if c.name == name), None)
        if column is not None:
            lines.extend([
                "",
                "## Target column statistics",
                f"Type: {column.inferred_semantic_type}. Distinct values: {column.unique_count:,}. "
                f"Missing: {_pct(column.missing_percentage)}.",
            ])
            stats = column.numerical_stats
            if stats is not None:
                lines.append(
                    f"Min {_num(stats.min)}, median {_num(stats.median)}, mean {_num(stats.mean)}, "
                    f"max {_num(stats.max)}, skewness {_num(stats.skewness)}."
                )
            categorical = column.categorical_stats
            if categorical is not None and categorical.top_categories:
                lines.append("Class balance:")
                for item in categorical.top_categories[:10]:
                    lines.append(f"- {item.get('value')}: {_pct(item.get('percentage'))}")
        return "\n".join(lines)

    def _preprocessing(self, analysis: AnalysisResultModel | None) -> str:
        lines = ["# Preprocessing plan"]
        plan = analysis.preprocessing_plan if analysis is not None else None
        steps = plan.steps if plan is not None else []
        if not steps:
            lines.append("No preprocessing plan is stored yet. Run the analysis to build one.")
            return "\n".join(lines)

        lines.append("Steps in the order the preprocessing engine recommends them.")
        for step in steps:
            lines.extend([
                "",
                f"## {step.order}. {step.title}",
                f"Columns: {', '.join(step.columns) or 'whole table'}",
                f"Why: {step.rationale}",
                f"Resolves: {step.addresses}",
            ])
            if step.params:
                settings = ", ".join(f"{key}={value}" for key, value in step.params.items())
                lines.append(f"Settings: {settings}")
        return "\n".join(lines)

    def _recommendations(self, analysis: AnalysisResultModel | None) -> str:
        lines = ["# Model recommendations", NO_MODEL_NOTE]
        recommendations = analysis.recommendations if analysis is not None else []
        if not recommendations:
            lines.extend(["", "No recommendation is stored yet. Run the analysis to score algorithms."])
            return "\n".join(lines)

        for rank, recommendation in enumerate(recommendations, 1):
            lines.extend([
                "",
                f"## {rank}. {recommendation.name}",
                f"Category: {recommendation.category}. Match score: {_num(recommendation.match_score)}.",
            ])
            for reason in recommendation.reasons:
                lines.append(f"- Fits because: {reason}")
            for caveat in recommendation.caveats:
                lines.append(f"- Watch out: {caveat}")
            needed = [item for item in recommendation.required_preprocessing if item]
            if needed:
                lines.append(f"- Needs first: {', '.join(needed)}")

        sensitivity = analysis.sensitivity if analysis is not None else None
        if sensitivity is not None:
            lines.extend([
                "",
                "## How stable this choice is",
                f"Stability: {sensitivity.stability}. {sensitivity.message}",
            ])
            for scenario in sensitivity.scenarios:
                lines.append(
                    f"- If {scenario.scenario} matters most ({scenario.priority}), "
                    f"the top choice becomes {scenario.top.name}."
                )
        return "\n".join(lines)

    def _exceptions(self, profile: DatasetProfileModel, analysis: AnalysisResultModel | None) -> str:
        signals = DatasetSignals.from_sources(profile, analysis)
        engine = OKFFusionEngine()
        engine.load_bundle()
        engine.fuse_knowledge()

        lines = [
            "# Exceptions that apply to this dataset",
            "Rules from the reviewed knowledge bundle whose exceptions this dataset triggers.",
        ]
        found = False
        for document in engine.fused_documents.values():
            for violation in engine.evaluate_active_exceptions(document, signals.okf_context()):
                found = True
                lines.extend([
                    "",
                    f"## {violation['title']}",
                    f"Severity: {violation['severity']}. Rule it overrides: {document.title}.",
                    f"Why it applies here: {violation['trigger_reason']}",
                    f"What to do instead: {violation['override_action']}",
                    f"Source: {violation['source']}",
                ])
        if not found:
            lines.extend(["", "None of the reviewed exceptions are triggered by the measured signals."])
        return "\n".join(lines)