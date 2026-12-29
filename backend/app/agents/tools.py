from __future__ import annotations

import json
import logging
import re

from pydantic import BaseModel, Field

from app.core.exceptions import DataMentorException, NotFoundError
from app.core.text import normalise
from app.db.repositories.analysis_repository import AnalysisRepository
from app.db.repositories.dataset_repository import DatasetModel, DatasetRepository
from app.db.repositories.profile_repository import DatasetProfileModel, ProfileRepository
from app.engines.analysis.service import DecisionAnalysisService
from app.engines.charts.schemas import ChartResult
from app.engines.charts.service import ChartService
from app.engines.charts.spec_builder import CONCEPT_STARTS, wants_a_chart
from app.engines.dataio import load_dataframe
from app.engines.profiling.service import ProfilingService
from app.engines.quality_fairness.service import QualityFairnessService
from app.engines.search import SearchService

from .exports import save_export
from .registry import ToolRegistry
from .row_filter import asks_for_subset, row_filter
from .sandbox import run_python
from .schemas import AgentContext, Route, RouteInput, ToolResult, ToolSpec
from .sql import MAX_EXPORT_ROWS, run_sql

logger = logging.getLogger(__name__)


class PreviewArgs(BaseModel):
    rows: int = Field(default=5, ge=1, le=20)


class ProfileArgs(BaseModel):
    pass


class QualityArgs(BaseModel):
    target_column: str | None = None


class RecommendArgs(BaseModel):
    goal: str = ""
    target_column: str | None = None


class ChartArgs(BaseModel):
    request: str = Field(min_length=1, max_length=500)


class SearchArgs(BaseModel):
    query: str = Field(min_length=2, max_length=200)


class PythonArgs(BaseModel):
    code: str = Field(min_length=1, max_length=8000)


class SqlArgs(BaseModel):
    query: str = Field(min_length=1, max_length=4000)


class ExportArgs(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    format: str = Field(default="csv", pattern="^(csv|xlsx)$")
    name: str = Field(default="query-result", max_length=80)
    # The reader's own words, so a plain-words filter can still narrow the query.
    request: str = Field(default="", max_length=2000)


async def _dataset(ctx: AgentContext) -> DatasetModel:
    if not ctx.dataset_id:
        raise DataMentorException(
            status_code=400,
            detail=(
                "No dataset has been uploaded to this project yet. "
                "Go to the Upload tab and add a CSV or Excel file, then come back and ask again."
            ),
        )
    dataset = await DatasetRepository(ctx.db).get(ctx.dataset_id)
    if dataset is None:
        raise NotFoundError("That dataset is no longer in this project.")
    return dataset


async def _profile_for(ctx: AgentContext, dataset: DatasetModel) -> DatasetProfileModel:
    profile = await ProfileRepository(ctx.db).find_by_dataset(str(dataset.id))
    if profile is None:
        profile = await ProfilingService(ctx.db).profile_dataset(str(dataset.id))
    return profile


def _rows_as_csv(columns: list[str], rows: list[dict], limit: int = 5) -> str:
    """The measured rows themselves. Only the summary reaches the model, so a
    promise of "the attached table" would leave it to imagine one."""
    lines = [",".join(columns)]
    lines.extend(
        ",".join(str(row.get(column, "")) for column in columns) for row in rows[:limit]
    )
    return "\n".join(lines)


async def preview_handler(args: PreviewArgs, ctx: AgentContext) -> ToolResult:
    dataset = await _dataset(ctx)
    frame = load_dataframe(dataset.storage_path, dataset.file_type, dataset.selected_sheet)
    head = frame.head(args.rows)
    rows = json.loads(head.to_json(orient="records", date_format="iso"))
    columns = [str(column) for column in frame.columns]
    return ToolResult(
        tool="read_dataset_preview",
        ok=True,
        summary=(
            f"{dataset.original_filename} holds {len(frame)} rows and {len(columns)} columns: "
            f"{', '.join(columns)}.\n{_rows_as_csv(columns, rows)}"
        ),
        data={
            "filename": dataset.original_filename,
            "columns": columns,
            "shape": [len(frame), len(columns)],
            "rows": rows,
        },
    )


async def profile_handler(args: ProfileArgs, ctx: AgentContext) -> ToolResult:
    dataset = await _dataset(ctx)
    profile = await _profile_for(ctx, dataset)
    columns = [
        {
            "name": column.name,
            "type": column.inferred_semantic_type,
            "missing_percentage": round(column.missing_percentage, 2),
            "unique_count": column.unique_count,
        }
        for column in profile.columns
    ]
    named = ", ".join(f"{column['name']} ({column['type']})" for column in columns[:30])
    more = f" and {len(columns) - 30} more" if len(columns) > 30 else ""
    return ToolResult(
        tool="profile_dataset",
        ok=True,
        summary=(
            f"{dataset.original_filename}: {profile.row_count} rows and {profile.column_count} columns "
            f"({profile.numerical_count} numeric, {profile.categorical_count} categorical, "
            f"{profile.datetime_count} date, {profile.text_count} text). "
            f"{profile.missing_cells_percentage:.1f}% of cells are missing and "
            f"{profile.duplicate_rows} rows are duplicates ({profile.duplicate_percentage:.1f}%). "
            f"Columns: {named}{more}."
        ),
        data={
            "row_count": profile.row_count,
            "column_count": profile.column_count,
            "missing_cells_percentage": profile.missing_cells_percentage,
            "duplicate_rows": profile.duplicate_rows,
            "columns": columns,
        },
    )


async def quality_handler(args: QualityArgs, ctx: AgentContext) -> ToolResult:
    dataset = await _dataset(ctx)
    await _profile_for(ctx, dataset)
    report = await QualityFairnessService(ctx.db).analyze(str(dataset.id), args.target_column)
    issues = [
        {
            "severity": issue.severity,
            "title": issue.title,
            "message": issue.message,
            "columns": issue.columns,
        }
        for issue in report.issues
    ]
    lines = [f"- [{issue['severity']}] {issue['title']}: {issue['message']}" for issue in issues[:8]]
    fairness = [f"- {finding.attribute}: {finding.message}" for finding in report.fairness[:4]]
    summary = (
        f"Quality score {report.overall_score:.0f} out of 100 for {report.row_count} rows "
        f"and {report.column_count} columns. {len(report.issues)} issues were found."
    )
    if lines:
        summary += "\n" + "\n".join(lines)
    if len(issues) > 8:
        summary += f"\n- {len(issues) - 8} further issues are in the attached report."
    if fairness:
        summary += "\nFairness findings:\n" + "\n".join(fairness)
    return ToolResult(
        tool="run_quality_check",
        ok=True,
        summary=summary,
        data={
            "overall_score": report.overall_score,
            "issues": issues,
            "fairness": [finding.model_dump(mode="json") for finding in report.fairness],
            "sensitive_attributes": report.sensitive_attributes,
        },
    )


async def recommend_handler(args: RecommendArgs, ctx: AgentContext) -> ToolResult:
    dataset = await _dataset(ctx)
    analyses = AnalysisRepository(ctx.db)
    analysis = await analyses.find_by_dataset(str(dataset.id))
    if analysis is None or analysis.status != "completed" or not analysis.recommendations:
        analysis = await DecisionAnalysisService(ctx.db).run(
            dataset_id=str(dataset.id),
            project_id=ctx.project_id,
            user_id=ctx.user_id,
            target_column=args.target_column,
            requirement=args.goal or ctx.message,
        )

    ranked = analysis.recommendations[:3]
    if not ranked:
        return ToolResult(
            tool="recommend_models",
            ok=False,
            summary="",
            error=(
                "The analysis completed but no algorithm in the catalogue supports this problem type, "
                "so there is nothing to recommend."
            ),
        )

    lines = []
    for item in ranked:
        line = f"- {item.name} ({item.category}, match {item.match_score:.2f})"
        if item.reasons:
            line += f": {item.reasons[0]}"
        if item.caveats:
            line += f" Caveat: {item.caveats[0]}"
        lines.append(line)

    problem = analysis.problem_type or analysis.suggested_problem_type or "this problem"
    target = analysis.target_column or analysis.suggested_target
    headline = f"For {problem.replace('_', ' ')}"
    if target:
        headline += f" with '{target}' as the target"
    return ToolResult(
        tool="recommend_models",
        ok=True,
        summary=(
            f"{headline}, the catalogue ranks these approaches:\n"
            + "\n".join(lines)
            + "\nThese are suitability rankings from the data profile, not measured performance. "
            "No model has been trained, so no accuracy or error figure exists."
        ),
        data={
            "problem_type": problem,
            "target_column": target,
            "recommendations": [item.model_dump(mode="json") for item in ranked],
        },
    )


async def chart_handler(args: ChartArgs, ctx: AgentContext) -> ToolResult:
    chart = await ChartService(ctx.db).build_from_message(
        project_id=ctx.project_id,
        user_id=ctx.user_id,
        message=args.request,
        dataset_id=ctx.dataset_id,
    )
    plotted = ", ".join(f"{point.label} = {point.y}" for point in chart.points[:12])
    summary = f"{chart.understanding} {chart.explanation}".strip()
    summary += f"\nRows behind it: {chart.row_count}. Points drawn: {len(chart.points)}."
    if plotted:
        summary += f"\nPlotted values: {plotted}."
    if chart.warning:
        summary += f"\nWarning shown to the user: {chart.warning}"
    return ToolResult(
        tool="build_chart",
        ok=True,
        summary=summary,
        data={"chart": chart.model_dump(mode="json")},
    )


async def search_handler(args: SearchArgs, ctx: AgentContext) -> ToolResult:
    response = await SearchService().search(args.query, max_results=5)
    if not response.results:
        return ToolResult(
            tool="web_search",
            ok=False,
            summary="",
            error=(
                f"The web search for '{args.query}' returned nothing usable, so there is no "
                "external source to quote. Answer from your own knowledge and say the search failed."
            ),
        )
    results = [
        {"title": item.title, "url": item.url, "snippet": item.snippet}
        for item in response.results
    ]
    lines = [f"- {item['title']}: {item['snippet']} (source: {item['url']})" for item in results]
    return ToolResult(
        tool="web_search",
        ok=True,
        summary=(
            f"Web search for '{args.query}' returned {len(results)} results:\n" + "\n".join(lines)
        ),
        data={"query": args.query, "results": results},
    )


async def python_handler(args: PythonArgs, ctx: AgentContext) -> ToolResult:
    path = (await _dataset(ctx)).storage_path if ctx.dataset_id else None
    outcome = await run_python(args.code, dataset_path=path)
    if not outcome.ok:
        return ToolResult(
            tool="run_python",
            ok=False,
            summary="",
            error=outcome.error or "The code did not produce a result.",
        )
    lines = []
    if outcome.stdout.strip():
        lines.append(outcome.stdout.strip())
    for frame in outcome.dataframes:
        lines.append(
            f"Table '{frame['name']}': {frame['shape'][0]} rows x {frame['shape'][1]} columns "
            f"({', '.join(frame['columns'])})."
        )
    return ToolResult(
        tool="run_python",
        ok=True,
        summary="\n".join(lines) or "The code ran but printed nothing and left no table behind.",
        data={
            "stdout": outcome.stdout,
            "dataframes": outcome.dataframes,
            "seconds": round(outcome.seconds, 3),
        },
    )


async def sql_handler(args: SqlArgs, ctx: AgentContext) -> ToolResult:
    path = (await _dataset(ctx)).storage_path
    outcome = await run_sql(args.query, dataset_path=path)
    if not outcome.ok:
        return ToolResult(
            tool="run_sql",
            ok=False,
            summary="",
            error=outcome.error or "The query did not produce a result.",
        )

    preview = "\n".join(
        ", ".join(f"{column}={row.get(column)}" for column in outcome.columns)
        for row in outcome.rows[:20]
    )
    limit_note = f" Only the first {outcome.row_count} rows are shown." if outcome.truncated else ""
    correction = f"{outcome.note}\n" if outcome.note else ""
    return ToolResult(
        tool="run_sql",
        ok=True,
        summary=f"{correction}{outcome.row_count} rows returned.{limit_note}\n{preview}",
        data={
            "query": outcome.query or args.query,
            "columns": outcome.columns,
            "rows": outcome.rows,
            "row_count": outcome.row_count,
            "truncated": outcome.truncated,
            "seconds": round(outcome.seconds, 3),
        },
    )


async def export_handler(args: ExportArgs, ctx: AgentContext) -> ToolResult:
    dataset = await _dataset(ctx)
    path = dataset.storage_path
    request = args.request or ctx.message
    query = args.query
    applied = ""
    unreadable = False
    if not _WHERE.search(query):
        profile = await _profile_for(ctx, dataset)
        columns = [
            (column.name, column.inferred_semantic_type == "numerical")
            for column in profile.columns
        ]
        conditions = row_filter(request, columns)
        if conditions:
            query = _narrow(query, conditions)
            applied = conditions
        elif asks_for_subset(request) and not _LIMIT.search(query):
            unreadable = True

    outcome = await run_sql(
        query, dataset_path=path, timeout=60, max_rows=MAX_EXPORT_ROWS
    )
    if not outcome.ok:
        return ToolResult(
            tool="export_table",
            ok=False,
            summary="",
            error=outcome.error or "The query did not produce a result to export.",
        )

    file_path = save_export(outcome.rows, outcome.columns, args.format, ctx.user_id, args.name)
    correction = f"{outcome.note}\n" if outcome.note else ""
    detail = f" Filter applied: {applied}." if applied else ""
    if unreadable:
        detail = (
            " No row filter could be read from the request, so every row was exported. "
            'To narrow it, name a column and a value, for example "where Contract is '
            "'Two year'\"."
        )
    return ToolResult(
        tool="export_table",
        ok=True,
        summary=(
            f"{correction}"
            f"Saved {outcome.row_count} rows and {len(outcome.columns)} columns "
            f"to {file_path.name}.{detail} The file is offered to the reader as a download.\n"
            f"{_rows_as_csv(outcome.columns, outcome.rows)}"
        ),
        data={
            "attachment": {
                "filename": file_path.name,
                "format": args.format,
                "row_count": outcome.row_count,
                "column_count": len(outcome.columns),
                "download_url": f"/api/v1/chat/exports/{file_path.name}",
            }
        },
    )


def preview_arguments(data: RouteInput) -> dict:
    match = re.search(r"first (\d+) rows?", data.text)
    if match:
        return {"rows": max(1, min(20, int(match.group(1))))}
    return {}


def recommend_arguments(data: RouteInput) -> dict:
    return {"goal": data.message}


def chart_arguments(data: RouteInput) -> dict:
    return {"request": data.message}


_SEARCH_LEAD = re.compile(
    r"^(?:please )?(?:search(?: the (?:web|internet))? for|web search for|look up|"
    r"find(?: me)?(?: the)? latest(?: on)?)\s+"
)


def search_arguments(data: RouteInput) -> dict:
    query = _SEARCH_LEAD.sub("", data.text).strip()
    return {"query": query or data.text}


_FENCE = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def python_arguments(data: RouteInput) -> dict:
    """Only literal code can be routed without a model. Anything else needs the planner."""
    match = _FENCE.search(data.message)
    return {"code": match.group(1).strip()} if match else {}


_SQL_FENCE = re.compile(r"```sql\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
# "select the first 5 rows" is English, not a query, so a bare SELECT only counts
# when it reads like one all the way to a FROM.
_BARE_SELECT = re.compile(
    r"\b(with\s+\w+\s+as\s*\(.*?\)\s*select|select)\b.*?\bfrom\b",
    re.DOTALL | re.IGNORECASE,
)
_ROW_COUNT = re.compile(r"\b(\d+)\s+rows?\b", re.IGNORECASE)
_WHERE = re.compile(r"\bwhere\b", re.IGNORECASE)
_LIMIT = re.compile(r"\s+limit\s+\d+\s*$", re.IGNORECASE)


def _narrow(query: str, conditions: str) -> str:
    """Add the filter, keeping any LIMIT last where SQL requires it."""
    limit = _LIMIT.search(query)
    tail = limit.group(0) if limit else ""
    base = query[: limit.start()] if limit else query
    return f"{base} WHERE {conditions}{tail}"


def sql_in(message: str) -> str:
    """The query the reader actually typed, whether fenced or written inline."""
    fenced = _SQL_FENCE.search(message)
    if fenced:
        return fenced.group(1).strip().rstrip(";")
    bare = _BARE_SELECT.search(message)
    return message[bare.start():].strip().rstrip(";") if bare else ""


def _query_for_export(message: str) -> str:
    """The typed query, or a whole-table read limited to the row count asked for.

    A filter written in plain words is added by the handler, which is where the
    real column names are available to validate it against.
    """
    typed = sql_in(message)
    if typed:
        return typed
    count = _ROW_COUNT.search(message)
    limit = f" LIMIT {int(count.group(1))}" if count else ""
    return f"SELECT * FROM data{limit}"


def sql_arguments(data: RouteInput) -> dict:
    query = sql_in(data.message)
    return {"query": query} if query else {}


def export_arguments(data: RouteInput) -> dict:
    fmt = "xlsx" if re.search(r"\b(excel|xlsx|spreadsheet)\b", data.text) else "csv"
    return {
        "query": _query_for_export(data.message),
        "format": fmt,
        "request": data.message,
    }


# A saving verb aimed at a file format, either as its direct object ("make a csv")
# or through a connector ("save the north rows to a csv file"). The substring list
# below misses these because words sit between the verb and the format.
_SAVE_TO_FILE = re.compile(
    r"\b(?:save|write|put|dump|generate|create|make|give)\b"
    r"\s+(?:me\s+|us\s+)?"
    r"(?:(?:a|an|the)\s+)?"
    r"(?:.{0,120}?\b(?:to|as|into|in)\s+(?:(?:a|an|the)\s+)?)?"
    r"(?:csv|excel|xlsx|spreadsheet)\b"
)


def wants_an_export(message: str) -> bool:
    """A download is offered when the reader asks for a file, not how to make one."""
    text = normalise(message)
    asks_for_file = any(
        phrase in text
        for phrase in ("export", "download", "save as", "save to", "give me a file", "to csv", "to excel")
    ) or bool(_SAVE_TO_FILE.search(text))
    if not asks_for_file:
        return False
    return bool(sql_in(message)) or not text.startswith(CONCEPT_STARTS)


def build_registry() -> ToolRegistry:
    """The capabilities the assistant is allowed to use, each wired to a real engine."""
    registry = ToolRegistry()
    registry.register(
        ToolSpec(
            name="read_dataset_preview",
            description="shows the first rows and the column names of the selected dataset file",
            arguments=PreviewArgs,
            handler=preview_handler,
            routes=(
                Route(
                    patterns=(
                        r"preview",
                        r"first \d+ rows?",
                        r"sample rows?",
                        r"show me the data",
                        r"what does the data look like",
                    ),
                    arguments=preview_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="profile_dataset",
            description="counts rows, columns and missing values and reports the type of every column",
            arguments=ProfileArgs,
            handler=profile_handler,
            routes=(
                Route(
                    patterns=(
                        r"profile",
                        r"how many rows",
                        r"how many columns",
                        r"column types?",
                        r"missing",
                        r"summarise the data",
                        r"summarize the data",
                        r"what columns",
                    )
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="run_quality_check",
            description="scores data quality and lists duplicates, outliers, leakage and fairness problems",
            arguments=QualityArgs,
            handler=quality_handler,
            routes=(
                Route(
                    patterns=(
                        r"quality",
                        r"duplicate",
                        r"fairness",
                        r"\bbias\b",
                        r"leakage",
                        r"outlier",
                        r"clean the data",
                    )
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="recommend_models",
            description="ranks which machine learning approach suits the goal, with reasons and caveats",
            arguments=RecommendArgs,
            handler=recommend_handler,
            routes=(
                Route(
                    patterns=(
                        r"which model",
                        r"what model",
                        r"which algorithm",
                        r"best algorithm",
                        r"recommend a model",
                        r"model should i use",
                    ),
                    arguments=recommend_arguments,
                ),
                Route(
                    intents=(
                        "binary_classification",
                        "multiclass_classification",
                        "regression",
                        "clustering",
                        "time_series",
                    ),
                    arguments=recommend_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="build_chart",
            description="draws a chart from the selected dataset and explains what it shows",
            arguments=ChartArgs,
            handler=chart_handler,
            routes=(
                Route(
                    weight=2.0,
                    predicate=lambda data: wants_a_chart(data.message),
                    arguments=chart_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="web_search",
            description="searches the internet for current information and returns sources to cite",
            arguments=SearchArgs,
            handler=search_handler,
            routes=(
                Route(
                    patterns=(
                        r"search the (?:web|internet)",
                        r"web search",
                        r"look up",
                        r"find(?: me)?(?: the)? latest",
                    ),
                    arguments=search_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="run_python",
            description="runs Python code in a sandbox with the dataset loaded as df and returns printed output and tables",
            arguments=PythonArgs,
            handler=python_handler,
            routes=(
                Route(
                    patterns=(r"run (?:this|the) code", r"execute (?:this|the) code", r"run this python"),
                    arguments=python_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="run_sql",
            description=(
                "runs one read-only SQL SELECT against the selected dataset and returns the "
                "resulting rows. The dataset is the table 'data': write FROM data, because no "
                "other table exists. Use it whenever the reader asks for a query to be written "
                "and run, not only when they typed one."
            ),
            arguments=SqlArgs,
            handler=sql_handler,
            routes=(
                Route(
                    # A query the reader typed outranks a chart guessed from the same words.
                    weight=2.5,
                    predicate=lambda data: bool(sql_in(data.message)) and not wants_an_export(data.message),
                    arguments=sql_arguments,
                ),
            ),
        )
    )
    registry.register(
        ToolSpec(
            name="export_table",
            description=(
                "runs a read-only SQL SELECT and saves the full result as a CSV or Excel "
                "file the reader can download"
            ),
            arguments=ExportArgs,
            handler=export_handler,
            routes=(
                Route(
                    weight=3.0,
                    predicate=lambda data: wants_an_export(data.message),
                    arguments=export_arguments,
                ),
            ),
        )
    )
    return registry


def attachment_from_result(result: ToolResult) -> dict | None:
    """The download the export tool produced, so the chat bubble can offer it."""
    payload = result.data.get("attachment")
    return payload if result.ok and isinstance(payload, dict) else None


def chart_from_result(result: ToolResult) -> ChartResult | None:
    """Rebuilds the chart a build_chart call produced, so the chat bubble can draw it."""
    payload = result.data.get("chart")
    if not result.ok or not isinstance(payload, dict):
        return None
    return ChartResult.model_validate(payload)