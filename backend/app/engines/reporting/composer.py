"""Compose a shareable report strictly from stored analysis records.

Every line in the output traces back to a value that was actually computed and
saved. Nothing is inferred by an LLM and nothing is invented: when a record is
missing, the section that would need it is simply left out.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

Tone = Literal["neutral", "info", "good", "warn", "bad"]

_SEVERITY_TONE: dict[str, Tone] = {"critical": "bad", "warning": "warn", "info": "info"}
_STABILITY_TONE: dict[str, Tone] = {"stable": "good", "moderate": "warn", "volatile": "bad"}
_STABILITY_LABEL: dict[str, str] = {
    "stable": "the recommendation holds across priorities",
    "moderate": "the recommendation shifts under some priorities",
    "volatile": "the recommendation depends heavily on the stated priority",
}
_PRIORITY_LABEL: dict[str, str] = {
    "interpretability_first": "If you need to explain every decision",
    "accuracy_first": "If getting it right matters most",
    "speed_first": "If it has to answer instantly",
    "robustness_first": "If the data is messy or shifting",
}

SCOPE_NOTE = (
    "This report explains and recommends. No model was trained to produce it, and no accuracy, "
    "F1, or AUC figure is reported anywhere in it. The preparation steps are instructions for you "
    "to apply in your own tooling; the original uploaded file was never modified."
)


class MetricItem(BaseModel):
    label: str
    value: str
    hint: str | None = None


class ReportItem(BaseModel):
    title: str
    body: str | None = None
    chips: list[str] = Field(default_factory=list)
    tone: Tone = "neutral"
    meta: str | None = None


class ReportTable(BaseModel):
    columns: list[str]
    rows: list[list[str]]


class ReportSection(BaseModel):
    id: str
    title: str
    lead: str | None = None
    paragraphs: list[str] = Field(default_factory=list)
    metrics: list[MetricItem] = Field(default_factory=list)
    table: ReportTable | None = None
    items: list[ReportItem] = Field(default_factory=list)
    note: str | None = None


class ComposedReport(BaseModel):
    title: str
    project_name: str
    dataset_name: str
    generated_at: datetime
    engine_version: str
    target_column: str | None = None
    problem_type: str | None = None
    sections: list[ReportSection] = Field(default_factory=list)


def _label(value: str | None) -> str:
    return (value or "").replace("_", " ").strip()


def _int(value: Any) -> str:
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return "—"


def _pct(value: Any) -> str:
    try:
        return f"{float(value):.1f}%"
    except (TypeError, ValueError):
        return "—"


def _score(value: Any) -> str:
    try:
        return f"{round(float(value))}/100"
    except (TypeError, ValueError):
        return "—"


def _summary_section(project: Any, dataset: Any, profile: Any, analysis: Any) -> ReportSection:
    quality: dict[str, Any] = analysis.quality or {}
    metrics = [
        MetricItem(label="Rows", value=_int(profile.row_count if profile else quality.get("row_count"))),
        MetricItem(label="Columns", value=_int(profile.column_count if profile else quality.get("column_count"))),
        MetricItem(label="Data health", value=_score(quality.get("overall_score")) if quality else "—"),
        MetricItem(label="Problems found", value=_int(len(analysis.problems))),
        MetricItem(
            label="Preparation steps",
            value=_int(len(analysis.preprocessing_plan.steps)) if analysis.preprocessing_plan else "0",
        ),
        MetricItem(label="Algorithms ranked", value=_int(len(analysis.recommendations))),
    ]

    paragraphs: list[str] = []
    if analysis.target_column:
        paragraphs.append(
            f"The analysis treats '{analysis.target_column}' as the column to predict"
            + (f", as a {_label(analysis.problem_type)} problem." if analysis.problem_type else ".")
        )
    else:
        paragraphs.append(
            "No column was confirmed as the thing to predict, so the algorithm ranking below is based on the "
            "dataset shape alone."
        )
    if analysis.sensitivity:
        paragraphs.append(
            f"Under the priority stress test, {_STABILITY_LABEL.get(analysis.sensitivity.stability, analysis.sensitivity.stability)}."
        )

    return ReportSection(
        id="summary",
        title="Summary",
        lead=f"What DataMentor found in {dataset.original_filename if dataset else 'this dataset'}.",
        paragraphs=paragraphs,
        metrics=metrics,
        note=(
            f"Project requirement: {project.requirement}"
            if project and getattr(project, "requirement", "")
            else None
        ),
    )


def _goal_section(project: Any, analysis: Any) -> ReportSection | None:
    intent = analysis.intent
    requirement = (analysis.requirement or "").strip() or (getattr(project, "requirement", "") or "").strip()
    goal = (intent.goal_statement if intent else None) or None

    if not requirement and not goal:
        return None

    paragraphs: list[str] = []
    if requirement:
        paragraphs.append(f"You asked for: {requirement}")
    if goal:
        paragraphs.append(f"DataMentor read that as: {goal}")

    items: list[ReportItem] = []
    if intent:
        items.append(ReportItem(title="Task type", body=_label(intent.problem_type), tone="info"))
        items.append(ReportItem(title="Priority", body=_label(intent.priority)))
        if intent.constraints:
            items.append(
                ReportItem(
                    title="Constraints it respected",
                    body="; ".join(intent.constraints),
                )
            )
        if intent.domain_hints:
            items.append(ReportItem(title="Domain hints used", body="; ".join(intent.domain_hints)))

    return ReportSection(
        id="goal",
        title="The goal",
        lead="Everything downstream follows from this reading of your request.",
        paragraphs=paragraphs,
        items=items,
    )


def _data_section(profile: Any) -> ReportSection | None:
    if not profile:
        return None

    metrics = [
        MetricItem(label="Rows", value=_int(profile.row_count)),
        MetricItem(label="Columns", value=_int(profile.column_count)),
        MetricItem(
            label="Empty cells",
            value=_pct(profile.missing_cells_percentage),
            hint=f"{_int(profile.missing_cells_total)} cells",
        ),
        MetricItem(
            label="Duplicate rows",
            value=_pct(profile.duplicate_percentage),
            hint=f"{_int(profile.duplicate_rows)} rows",
        ),
        MetricItem(
            label="Column types",
            value=(
                f"{profile.numerical_count} numerical · {profile.categorical_count} categorical · "
                f"{profile.datetime_count} datetime"
            ),
        ),
        MetricItem(
            label="Size in memory",
            value=f"{profile.memory_usage_bytes / 1024:,.1f} KB" if profile.memory_usage_bytes else "—",
        ),
    ]

    table = ReportTable(
        columns=["Column", "Read as", "Distinct values", "Empty"],
        rows=[
            [
                column.name,
                _label(column.inferred_semantic_type),
                _int(column.unique_count),
                _pct(column.missing_percentage),
            ]
            for column in profile.columns
        ],
    )

    return ReportSection(
        id="data",
        title="The data",
        lead="What the file actually contains, as measured during profiling.",
        metrics=metrics,
        table=table,
    )


def _quality_section(analysis: Any) -> ReportSection | None:
    quality: dict[str, Any] | None = analysis.quality
    if not quality:
        return None

    issues: list[dict[str, Any]] = quality.get("issues") or []
    fairness: list[dict[str, Any]] = quality.get("fairness") or []
    sensitive: list[str] = quality.get("sensitive_attributes") or []

    items = [
        ReportItem(
            title=issue.get("title") or _label(issue.get("check")),
            body=issue.get("message"),
            chips=list(issue.get("columns") or []),
            tone=_SEVERITY_TONE.get(issue.get("severity", "info"), "info"),
            meta=_label(issue.get("severity")),
        )
        for issue in issues
    ]
    items += [
        ReportItem(
            title=f"Fairness — {finding.get('attribute', 'unknown column')}",
            body=finding.get("message"),
            chips=[_label(finding.get("finding_type"))],
            tone="warn",
        )
        for finding in fairness
    ]

    paragraphs: list[str] = []
    if sensitive:
        paragraphs.append(
            "Columns that describe people were detected: "
            + ", ".join(sensitive)
            + ". These can carry bias, so keep them only if the decision genuinely needs them."
        )
    if not items:
        paragraphs.append(
            "No quality or fairness findings were raised: missing values, duplicates, and column types are consistent."
        )

    return ReportSection(
        id="quality",
        title="Data health and fairness",
        lead=f"Overall score {_score(quality.get('overall_score'))}. Read this before trusting any downstream result.",
        paragraphs=paragraphs,
        items=items,
    )


def _target_section(analysis: Any) -> ReportSection:
    items: list[ReportItem] = []
    if analysis.target_column:
        items.append(
            ReportItem(
                title="Confirmed target",
                body=analysis.target_column,
                chips=[_label(analysis.problem_type)] if analysis.problem_type else [],
                tone="good",
            )
        )
    if analysis.suggested_target and analysis.suggested_target != analysis.target_column:
        items.append(
            ReportItem(
                title="Originally suggested",
                body=analysis.suggested_target,
                meta="changed by you before this run",
                tone="warn",
            )
        )

    table = None
    if analysis.target_candidates:
        table = ReportTable(
            columns=["Column", "Likelihood it is the target", "Why"],
            rows=[
                [
                    candidate.column,
                    f"{round(candidate.score)}/100",
                    "; ".join(candidate.reasons) if candidate.reasons else "—",
                ]
                for candidate in analysis.target_candidates
            ],
        )

    return ReportSection(
        id="target",
        title="What is being predicted",
        lead="One column has to be the answer you want; every later stage assumes it is this one.",
        items=items,
        table=table,
        note=None if analysis.target_column else "No target was confirmed for this run.",
    )


def _problems_section(analysis: Any) -> ReportSection:
    items = [
        ReportItem(
            title=problem.title,
            body=problem.description,
            chips=list(problem.evidence_columns),
            tone=_SEVERITY_TONE.get(problem.severity, "info"),
            meta=f"affects {_label(problem.affects)}",
        )
        for problem in analysis.problems
    ]
    return ReportSection(
        id="problems",
        title="Problems found",
        lead="The issues that quietly ruin results, each with what it damages if skipped.",
        items=items,
        note=None if items else "No blocking problems were identified for this dataset.",
    )


def _preparation_section(analysis: Any) -> ReportSection | None:
    plan = analysis.preprocessing_plan
    if not plan or not plan.steps:
        return None

    items = [
        ReportItem(
            title=f"{step.order}. {step.title}",
            body=step.rationale,
            chips=list(step.columns[:12]),
            meta=f"{_label(step.action)}" + (f" · fixes {_label(step.addresses)}" if step.addresses else ""),
        )
        for step in sorted(plan.steps, key=lambda step: step.order)
    ]

    metrics: list[MetricItem] = []
    preview = analysis.preprocessing_preview
    if preview:
        metrics = [
            MetricItem(label="Rows", value=f"{_int(preview.rows_before)} → {_int(preview.rows_after)}"),
            MetricItem(label="Columns", value=f"{_int(preview.columns_before)} → {_int(preview.columns_after)}"),
            MetricItem(
                label="Removed",
                value=", ".join(preview.dropped_columns) if preview.dropped_columns else "none",
            ),
            MetricItem(
                label="Created",
                value=", ".join(preview.added_columns) if preview.added_columns else "none",
            ),
        ]

    return ReportSection(
        id="preparation",
        title="How to prepare the data",
        lead="An ordered list of fixes, in the sequence they should be applied.",
        metrics=metrics,
        items=items,
        note="These are instructions. Applying them is your step, in your own tooling.",
    )


def _options_section(analysis: Any) -> ReportSection:
    items = [
        ReportItem(
            title=f"{index}. {recommendation.name}",
            body="; ".join(recommendation.reasons) if recommendation.reasons else None,
            chips=[_label(recommendation.category)] + [_label(step) for step in recommendation.required_preprocessing],
            tone="good" if index == 1 else "neutral",
            meta=(
                f"fit {_score(recommendation.match_score)}"
                + (f" · watch out: {'; '.join(recommendation.caveats)}" if recommendation.caveats else "")
            ),
        )
        for index, recommendation in enumerate(analysis.recommendations, start=1)
    ]
    return ReportSection(
        id="options",
        title="Which algorithms suit this problem",
        lead="Ranked by fit to the data and the stated goal, not by measured performance.",
        items=items,
        note=None if items else "No algorithm was a clear fit for this dataset and goal.",
    )


def _sensitivity_section(analysis: Any) -> ReportSection | None:
    sensitivity = analysis.sensitivity
    if not sensitivity:
        return None

    table = ReportTable(
        columns=["If you prioritise", "Top pick", "Fit"],
        rows=[
            [
                _PRIORITY_LABEL.get(scenario.scenario, _label(scenario.scenario)),
                scenario.top.name,
                _score(scenario.top.match_score),
            ]
            for scenario in sensitivity.scenarios
        ],
    )

    return ReportSection(
        id="sensitivity",
        title="Would the answer change?",
        lead=f"Verdict: {_label(sensitivity.stability)} — {_STABILITY_LABEL.get(sensitivity.stability, '')}".rstrip(" —"),
        paragraphs=[sensitivity.message] if sensitivity.message else [],
        table=table,
        note=f"Starting point was {sensitivity.baseline_top_name}.",
    )


def _scope_section(analysis: Any) -> ReportSection:
    return ReportSection(
        id="scope",
        title="Scope and limits",
        paragraphs=[SCOPE_NOTE],
        metrics=[
            MetricItem(label="Analysis engine", value=analysis.engine_version),
            MetricItem(
                label="Analysis recorded",
                value=analysis.updated_at.strftime("%Y-%m-%d %H:%M UTC")
                if getattr(analysis, "updated_at", None)
                else "—",
            ),
        ],
    )


def compose_report(*, project: Any, dataset: Any, profile: Any, analysis: Any) -> ComposedReport:
    project_name = getattr(project, "name", None) or "Untitled project"
    dataset_name = getattr(dataset, "original_filename", None) or "Untitled dataset"

    sections = [
        section
        for section in (
            _summary_section(project, dataset, profile, analysis),
            _goal_section(project, analysis),
            _data_section(profile),
            _quality_section(analysis),
            _target_section(analysis),
            _problems_section(analysis),
            _preparation_section(analysis),
            _options_section(analysis),
            _sensitivity_section(analysis),
            _scope_section(analysis),
        )
        if section is not None
    ]

    return ComposedReport(
        title=f"{project_name} — decision analysis report",
        project_name=project_name,
        dataset_name=dataset_name,
        generated_at=datetime.now(timezone.utc),
        engine_version=analysis.engine_version,
        target_column=analysis.target_column,
        problem_type=analysis.problem_type,
        sections=sections,
    )


def render_markdown(report: ComposedReport) -> str:
    lines: list[str] = [f"# {report.title}", ""]
    lines += [
        f"Dataset: {report.dataset_name}  ",
        f"Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M UTC')}  ",
        f"Analysis engine: {report.engine_version}",
        "",
    ]

    for section in report.sections:
        lines += [f"## {section.title}", ""]
        if section.lead:
            lines += [f"_{section.lead}_", ""]
        for paragraph in section.paragraphs:
            lines += [paragraph, ""]
        if section.metrics:
            lines += ["| | |", "| --- | --- |"]
            lines += [f"| {metric.label} | {metric.value}{' — ' + metric.hint if metric.hint else ''} |" for metric in section.metrics]
            lines.append("")
        if section.table:
            lines += ["| " + " | ".join(section.table.columns) + " |"]
            lines += ["| " + " | ".join(["---"] * len(section.table.columns)) + " |"]
            lines += ["| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in section.table.rows]
            lines.append("")
        for item in section.items:
            lines.append(f"**{item.title}**" + (f" — {item.meta}" if item.meta else ""))
            if item.body:
                lines += ["", item.body]
            if item.chips:
                lines += ["", " · ".join(f"`{chip}`" for chip in item.chips)]
            lines.append("")
        if section.note:
            lines += [f"> {section.note}", ""]

    return "\n".join(lines).rstrip() + "\n"


_HTML_STYLE = """
body { font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
       color: #0f172a; margin: 0; padding: 40px; line-height: 1.6; }
h1 { font-size: 26px; margin: 0 0 4px; }
h2 { font-size: 18px; margin: 34px 0 6px; padding-bottom: 6px; border-bottom: 1px solid #e2e8f0; }
.meta { color: #64748b; font-size: 13px; margin-bottom: 24px; }
.lead { color: #475569; font-size: 14px; font-style: italic; margin: 0 0 12px; }
.metrics { display: flex; flex-wrap: wrap; gap: 10px; margin: 12px 0; }
.metric { border: 1px solid #e2e8f0; border-radius: 10px; padding: 10px 14px; min-width: 130px; }
.metric span { display: block; color: #64748b; font-size: 11px; text-transform: uppercase; letter-spacing: .08em; }
.metric strong { font-size: 18px; }
.metric em { display: block; color: #94a3b8; font-size: 11px; font-style: normal; }
table { border-collapse: collapse; width: 100%; font-size: 13px; margin: 12px 0; }
th, td { border: 1px solid #e2e8f0; padding: 7px 10px; text-align: left; vertical-align: top; }
th { background: #f8fafc; font-weight: 600; }
.item { border: 1px solid #e2e8f0; border-left-width: 3px; border-radius: 10px; padding: 12px 14px; margin: 10px 0; }
.item h3 { font-size: 14px; margin: 0 0 4px; }
.item p { margin: 0; font-size: 13px; color: #475569; }
.item .meta { margin: 6px 0 0; font-size: 12px; }
.chips { margin-top: 8px; }
.chip { display: inline-block; border: 1px solid #e2e8f0; background: #f8fafc; border-radius: 6px;
        padding: 1px 7px; font-size: 11px; color: #475569; margin: 0 4px 4px 0; }
.tone-bad { border-left-color: #ef4444; }
.tone-warn { border-left-color: #f59e0b; }
.tone-good { border-left-color: #10b981; }
.tone-info { border-left-color: #6366f1; }
.note { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
        padding: 10px 14px; font-size: 13px; color: #475569; margin: 12px 0; }
@media print { body { padding: 0; } h2 { page-break-after: avoid; } .item, table { page-break-inside: avoid; } }
"""


def render_html(report: ComposedReport) -> str:
    esc = html.escape
    parts: list[str] = [
        "<!doctype html>",
        '<html lang="en"><head><meta charset="utf-8">',
        f"<title>{esc(report.title)}</title>",
        f"<style>{_HTML_STYLE}</style></head><body>",
        f"<h1>{esc(report.title)}</h1>",
        '<div class="meta">',
        f"Dataset: {esc(report.dataset_name)}<br>",
        f"Generated: {esc(report.generated_at.strftime('%Y-%m-%d %H:%M UTC'))}<br>",
        f"Analysis engine: {esc(report.engine_version)}",
        "</div>",
    ]

    for section in report.sections:
        parts.append(f"<h2>{esc(section.title)}</h2>")
        if section.lead:
            parts.append(f'<p class="lead">{esc(section.lead)}</p>')
        for paragraph in section.paragraphs:
            parts.append(f"<p>{esc(paragraph)}</p>")

        if section.metrics:
            parts.append('<div class="metrics">')
            for metric in section.metrics:
                parts.append(
                    f'<div class="metric"><span>{esc(metric.label)}</span>'
                    f"<strong>{esc(metric.value)}</strong>"
                    + (f"<em>{esc(metric.hint)}</em>" if metric.hint else "")
                    + "</div>"
                )
            parts.append("</div>")

        if section.table:
            parts.append("<table><thead><tr>")
            parts += [f"<th>{esc(column)}</th>" for column in section.table.columns]
            parts.append("</tr></thead><tbody>")
            for row in section.table.rows:
                parts.append("<tr>" + "".join(f"<td>{esc(cell)}</td>" for cell in row) + "</tr>")
            parts.append("</tbody></table>")

        for item in section.items:
            parts.append(f'<div class="item tone-{item.tone}">')
            parts.append(f"<h3>{esc(item.title)}</h3>")
            if item.body:
                parts.append(f"<p>{esc(item.body)}</p>")
            if item.chips:
                parts.append('<div class="chips">' + "".join(f'<span class="chip">{esc(chip)}</span>' for chip in item.chips) + "</div>")
            if item.meta:
                parts.append(f'<p class="meta">{esc(item.meta)}</p>')
            parts.append("</div>")

        if section.note:
            parts.append(f'<div class="note">{esc(section.note)}</div>')

    parts.append("</body></html>")
    return "".join(parts)
