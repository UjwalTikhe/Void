from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import pandas as pd

from app.core.exceptions import (
    AuthorizationError,
    ChartBuildError,
    ChartSourceError,
    NotFoundError,
    PowerBINotConfiguredError,
    PowerBINotConnectedError,
)
from app.db.repositories.chart_repository import ChartModel, ChartRepository
from app.db.repositories.analysis_repository import AnalysisRepository
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import ProfileRepository
from app.engines.charts.dax import build_dax, rows_to_points
from app.engines.charts.evaluator import (
    MAX_POINTS,
    columns_from_frame,
    distinct_values,
    evaluate,
    explanation_of,
    marks_sentence,
)
from app.engines.charts.fields import FieldIndex
from app.engines.charts.schemas import (
    Aggregate,
    ChartEditResult,
    ChartKind,
    ChartPoint,
    ChartResult,
    ChartSelection,
    ChartSourceKind,
    ChartSpec,
    ColumnInfo,
)
from app.engines.charts.spec_builder import (
    apply_edit,
    build_spec,
    filters_from_selection,
    parse_request,
    scatter_axes,
    understanding_of,
)
from app.engines.dataio import load_dataframe
from app.engines.powerbi.service import PowerBIService

logger = logging.getLogger(__name__)

VALUE_SAMPLE_LIMIT = 40


@dataclass
class ChartSourceData:
    """Everything needed to redraw a chart, read fresh from its origin."""

    kind: ChartSourceKind
    name: str
    columns: list[ColumnInfo]
    frame: pd.DataFrame | None = None
    target: str | None = None


class ChartService:
    """Builds, edits and recomputes charts without ever writing to the source."""

    def __init__(self, db):
        self.db = db
        self.charts = ChartRepository(db)
        self.datasets = DatasetRepository(db)
        self.profiles = ProfileRepository(db)
        self.analyses = AnalysisRepository(db)
        self.powerbi = PowerBIService(db)

    # ---------------------------------------------------------------- sources

    async def resolve_dataset(self, project_id: str, user_id: str, dataset_id: str | None):
        """The file to chart: the one asked for, else this project's newest."""
        if dataset_id:
            dataset = await self.datasets.get(dataset_id)
            if not dataset:
                raise NotFoundError("That dataset is not available any more.")
            if dataset.user_id != str(user_id):
                raise AuthorizationError("That dataset belongs to someone else.")
            return dataset

        owned = [
            dataset
            for dataset in await self.datasets.find_by_project(project_id)
            if dataset.user_id == str(user_id)
        ]
        if not owned:
            raise ChartBuildError(
                "This project has no uploaded file yet, so there is nothing to chart. "
                "Upload a CSV or Excel file from the Upload Data page first."
            )
        owned.sort(key=lambda dataset: dataset.created_at, reverse=True)
        return owned[0]

    async def _dataset_source(self, dataset) -> ChartSourceData:
        if not dataset.storage_path or not os.path.exists(dataset.storage_path):
            raise ChartSourceError(
                f"The stored file for '{dataset.original_filename}' is missing from the server, "
                "so it cannot be charted. Upload it again."
            )
        try:
            frame = load_dataframe(dataset.storage_path, dataset.file_type, dataset.selected_sheet)
        except ValueError as exc:
            raise ChartSourceError(str(exc)) from exc
        except Exception as exc:  # a corrupt file must not surface as a traceback
            logger.warning("Could not read %s: %s", dataset.storage_path, exc)
            raise ChartSourceError(
                f"'{dataset.original_filename}' could not be read as a {dataset.file_type} file. "
                "Check that the file still opens in Excel, then upload it again."
            ) from exc

        profile = await self.profiles.find_by_dataset(str(dataset.id))
        semantic = {column.name: column.inferred_semantic_type for column in profile.columns} if profile else {}
        inferred = columns_from_frame(frame, semantic)

        columns = [
            ColumnInfo(
                name=str(name),
                semantic_type=inferred.get(str(name), "categorical"),
                dtype=str(frame[name].dtype),
                values=[] if inferred.get(str(name)) == "text" else distinct_values(frame, name, VALUE_SAMPLE_LIMIT),
            )
            for name in frame.columns
        ]
        return ChartSourceData(
            kind=ChartSourceKind.DATASET,
            name=dataset.original_filename,
            columns=columns,
            frame=frame,
            target=await self._target_of(str(dataset.id)),
        )

    async def _target_of(self, dataset_id: str) -> str | None:
        """The outcome column the analysis settled on, so "by target" can mean it."""
        analysis = await self.analyses.find_by_dataset(dataset_id)
        if analysis is None:
            return None
        return analysis.target_column or analysis.suggested_target

    async def _powerbi_columns(self, user_id: str, workspace_id: str, dataset_id: str) -> list[ColumnInfo]:
        status = await self.powerbi.status(user_id)
        if not status.configured:
            raise PowerBINotConfiguredError(status.missing_env_vars)
        if not status.connected:
            raise PowerBINotConnectedError()

        schema = await self.powerbi.get_schema(user_id, workspace_id, dataset_id)
        columns: list[ColumnInfo] = []
        for table in schema.tables:
            for column in table.columns:
                data_type = (column.data_type or "").lower()
                if any(token in data_type for token in ("int", "double", "decimal", "float", "number")):
                    semantic = "numerical"
                elif "date" in data_type or "time" in data_type:
                    semantic = "datetime"
                else:
                    semantic = "categorical"
                columns.append(
                    ColumnInfo(
                        name=column.name,
                        semantic_type=semantic,
                        dtype=column.data_type or "string",
                        table=table.name,
                        qualified=f"'{table.name}'[{column.name}]",
                    )
                )
        if not columns:
            raise ChartBuildError(
                "Power BI returned no columns for that dataset, so there is nothing to chart. "
                "Open the Power BI page and check the dataset schema."
            )
        return columns

    async def _source_for_chart(self, chart: ChartModel) -> ChartSourceData:
        if chart.source_kind is ChartSourceKind.POWERBI:
            if not chart.workspace_id or not chart.powerbi_dataset_id:
                raise ChartSourceError("This chart lost its Power BI dataset reference and cannot be redrawn.")
            columns = await self._powerbi_columns(chart.user_id, chart.workspace_id, chart.powerbi_dataset_id)
            return ChartSourceData(
                kind=ChartSourceKind.POWERBI,
                name=chart.powerbi_dataset_name or "Power BI dataset",
                columns=columns,
            )
        if not chart.dataset_id:
            raise ChartSourceError("This chart lost its dataset reference and cannot be redrawn.")
        dataset = await self.datasets.get(chart.dataset_id)
        if not dataset:
            raise ChartSourceError("The file behind this chart has been deleted, so it cannot be redrawn.")
        return await self._dataset_source(dataset)

    # ----------------------------------------------------------------- builds

    async def build_from_message(
        self,
        *,
        project_id: str,
        user_id: str,
        message: str,
        dataset_id: str | None = None,
        workspace_id: str | None = None,
        powerbi_dataset_id: str | None = None,
    ) -> ChartResult:
        if workspace_id and powerbi_dataset_id:
            columns = await self._powerbi_columns(user_id, workspace_id, powerbi_dataset_id)
            source = ChartSourceData(
                kind=ChartSourceKind.POWERBI,
                name=await self._powerbi_dataset_name(user_id, workspace_id, powerbi_dataset_id),
                columns=columns,
            )
            dataset = None
        else:
            dataset = await self.resolve_dataset(project_id, user_id, dataset_id)
            source = await self._dataset_source(dataset)

        index = FieldIndex(source.columns, target=source.target)
        parsed = parse_request(message, index)
        spec = build_spec(parsed, index)

        chart = ChartModel(
            user_id=str(user_id),
            project_id=project_id,
            source_kind=source.kind,
            dataset_id=str(dataset.id) if dataset else None,
            workspace_id=workspace_id,
            powerbi_dataset_id=powerbi_dataset_id,
            powerbi_dataset_name=source.name if source.kind is ChartSourceKind.POWERBI else None,
            spec=spec,
            request_text=message,
        )
        await self.charts.create(chart)

        result = await self._render(chart, source)
        if parsed.unresolved:
            result.warning = _unresolved_note(parsed.unresolved, source.columns)
        if chart.dax:
            await self.charts.update(str(chart.id), {"dax": chart.dax})
        return result

    async def edit_with_message(self, *, chart_id: str, user_id: str, message: str) -> ChartEditResult:
        chart = await self._owned_chart(chart_id, user_id)
        source = await self._source_for_chart(chart)
        index = FieldIndex(source.columns, target=source.target)
        parsed = parse_request(message, index, has_chart=True)
        spec, changes = apply_edit(chart.spec, parsed, index)
        chart.spec = spec
        chart.request_text = message

        result = await self._render(chart, source)
        if parsed.unresolved:
            result.warning = _unresolved_note(parsed.unresolved, source.columns)
        await self._persist(chart)
        return ChartEditResult(chart=result, changes=changes)

    async def apply_selection(self, *, user_id: str, selection: ChartSelection, message: str) -> ChartEditResult:
        chart = await self._owned_chart(selection.chart_id, user_id)
        source = await self._source_for_chart(chart)
        live = await self._render(chart, source)

        marked_ids = set(selection.point_ids)
        marked = [point for point in live.points if point.id in marked_ids]
        if not marked:
            return ChartEditResult(
                chart=live,
                changes=["The points you marked are not on the current chart, so nothing was changed."],
            )

        chart_filter = filters_from_selection(
            chart.spec,
            [(point.id, point.filter_value, point.series) for point in marked],
            selection.intent,
        )
        if chart_filter is None:
            return ChartEditResult(chart=live, changes=["There was nothing to turn into a filter."])

        already = {
            (item.field.name, item.op.value, tuple(sorted(item.values))) for item in chart.spec.filters
        }
        if (chart_filter.field.name, chart_filter.op.value, tuple(sorted(chart_filter.values))) in already:
            return ChartEditResult(chart=live, changes=[f"{chart_filter.label} is already applied."])

        spec = chart.spec.model_copy(deep=True)
        spec.filters.append(chart_filter)
        chart.spec = spec
        chart.request_text = message

        result = await self._render(chart, source)
        await self._persist(chart)
        verb = "Showing only" if selection.intent == "include" else "Hiding"
        return ChartEditResult(
            chart=result,
            changes=[f"{verb} the {len(marked)} point{'s' if len(marked) != 1 else ''} you marked."],
        )

    async def remove_filter(self, *, chart_id: str, user_id: str, index: int) -> ChartResult:
        chart = await self._owned_chart(chart_id, user_id)
        if index < 0 or index >= len(chart.spec.filters):
            raise NotFoundError("That filter is not on this chart.")
        spec = chart.spec.model_copy(deep=True)
        removed = spec.filters.pop(index)
        chart.spec = spec

        source = await self._source_for_chart(chart)
        result = await self._render(chart, source)
        result.understanding = f"Removed one view filter: {removed.label}. The rest still apply."
        await self._persist(chart)
        return result

    async def set_kind(self, *, chart_id: str, user_id: str, kind: ChartKind) -> ChartResult:
        chart = await self._owned_chart(chart_id, user_id)
        source = await self._source_for_chart(chart)
        spec = chart.spec.model_copy(deep=True)
        spec.kind = kind

        if kind is ChartKind.SCATTER and spec.aggregate is not Aggregate.NONE:
            axes = scatter_axes(FieldIndex(source.columns), spec.y.name if spec.y else None)
            if axes is None:
                raise ChartBuildError(
                    "A scatter chart needs two number columns, and this data does not have a pair. "
                    "A bar or line chart would show it better."
                )
            spec.x, spec.y = axes
            spec.aggregate = Aggregate.NONE

        chart.spec = spec
        result = await self._render(chart, source)
        await self._persist(chart)
        return result

    async def get_chart(self, *, chart_id: str, user_id: str) -> ChartResult:
        chart = await self._owned_chart(chart_id, user_id)
        source = await self._source_for_chart(chart)
        return await self._render(chart, source)

    # ---------------------------------------------------------------- helpers

    async def _owned_chart(self, chart_id: str, user_id: str) -> ChartModel:
        chart = await self.charts.find_for_user(chart_id, str(user_id))
        if not chart:
            raise NotFoundError("That chart is not available for this account.")
        return chart

    async def _persist(self, chart: ChartModel) -> None:
        await self.charts.update(
            str(chart.id),
            {"spec": chart.spec.model_dump(), "dax": chart.dax, "request_text": chart.request_text},
        )

    async def _powerbi_dataset_name(self, user_id: str, workspace_id: str, dataset_id: str) -> str:
        try:
            datasets = await self.powerbi.list_datasets(user_id, workspace_id)
        except Exception as exc:  # the name is cosmetic; failing must not block the chart
            logger.warning("Could not list Power BI datasets for a chart title: %s", exc)
            return "Power BI dataset"
        for entry in datasets:
            if entry.id == dataset_id:
                return entry.name
        return "Power BI dataset"

    async def _render(self, chart: ChartModel, source: ChartSourceData) -> ChartResult:
        spec = chart.spec
        known = {column.name for column in source.columns}
        unknown = [field.name for field in (spec.x, spec.y, spec.series) if field and field.name not in known]
        if unknown:
            where = "Power BI dataset" if source.kind is ChartSourceKind.POWERBI else "file"
            raise ChartBuildError(
                f"These columns are not in the {where} any more: " + ", ".join(unknown)
                + ". Ask for the chart again and I will rebuild it from the current columns."
            )

        if source.kind is ChartSourceKind.POWERBI:
            query = build_dax(spec)
            chart.dax = query
            rows = await self.powerbi.execute_query(
                chart.user_id, chart.workspace_id or "", chart.powerbi_dataset_id or "", query
            )
            points = rows_to_points(spec, rows)
            truncated = len(points) > MAX_POINTS
            points = points[:MAX_POINTS] if truncated else points
            warning = (
                f"Power BI returned {len(rows)} rows, so the first {MAX_POINTS} are drawn."
                if truncated
                else None
            )
            result = ChartResult(
                chart_id=str(chart.id or ""),
                spec=spec,
                points=points,
                series_names=sorted({point.series for point in points if point.series}),
                row_count=len(rows),
                truncated=truncated,
                source_kind=source.kind,
                source_name=source.name,
                dax=query,
                explanation=_powerbi_explanation(spec, points),
            )
        else:
            if source.frame is None:
                raise ChartSourceError("The file behind this chart could not be read.")
            evaluated = evaluate(spec, source.frame)
            chart.dax = None
            result = ChartResult(
                chart_id=str(chart.id or ""),
                spec=spec,
                points=evaluated.points,
                series_names=evaluated.series_names,
                row_count=evaluated.row_count,
                truncated=evaluated.truncated,
                source_kind=source.kind,
                source_name=source.name,
                dax=None,
                explanation=explanation_of(spec, evaluated),
                warning=evaluated.warning,
            )

        result.understanding = understanding_of(spec, source.name)
        return result


def _unresolved_note(unresolved: list[str], columns: list[ColumnInfo]) -> str:
    names = ", ".join(column.name for column in columns[:12])
    words = ", ".join(f"'{value}'" for value in unresolved[:4])
    return f"I could not tell which column {words} belongs to, so it was not filtered. The columns are: {names}."


def _powerbi_explanation(spec: ChartSpec, points: list[ChartPoint]) -> str:
    if not points:
        return "Power BI returned no rows for this query."
    text = marks_sentence(spec)
    ranked = sorted((point for point in points if point.y is not None), key=lambda p: p.y or 0, reverse=True)
    if ranked:
        text += f" The largest is {ranked[0].label} at {ranked[0].y:,.4g}."
    if spec.filters:
        text += " " + ", ".join(item.label for item in spec.filters)
        text += " — hidden here, still present in the dataset."
    return text
