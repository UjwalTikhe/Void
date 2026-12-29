from __future__ import annotations

from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class ChartSourceKind(str, Enum):
    DATASET = "dataset"
    POWERBI = "powerbi"


class ChartKind(str, Enum):
    BAR = "bar"
    LINE = "line"
    AREA = "area"
    SCATTER = "scatter"
    PIE = "pie"
    TABLE = "table"


class Aggregate(str, Enum):
    SUM = "sum"
    MEAN = "mean"
    COUNT = "count"
    MIN = "min"
    MAX = "max"
    NONE = "none"


class FilterOp(str, Enum):
    IN = "in"
    NOT_IN = "not_in"
    GT = "gt"
    GTE = "gte"
    LT = "lt"
    LTE = "lte"
    BETWEEN = "between"
    NOT_BETWEEN = "not_between"


SortMode = Literal["x", "value_desc", "value_asc", "none"]
FilterOrigin = Literal["chat", "chart"]


class ChartField(BaseModel):
    """One column the chart reads.

    ``name`` is what the reader sees. ``column`` is what the data source needs:
    the exact DataFrame column for an uploaded file, or the qualified
    ``'Table'[Column]`` reference for Power BI.
    """

    name: str
    column: str
    table: str | None = None
    semantic_type: str = "categorical"


class ChartFilter(BaseModel):
    """A non-destructive view filter. The source file is never rewritten."""

    field: ChartField
    op: FilterOp
    values: list[str] = Field(default_factory=list)
    lower: str | None = None
    upper: str | None = None
    label: str
    origin: FilterOrigin = "chat"


class ChartSpec(BaseModel):
    kind: ChartKind = ChartKind.BAR
    x: ChartField
    y: ChartField | None = None
    aggregate: Aggregate = Aggregate.COUNT
    series: ChartField | None = None
    filters: list[ChartFilter] = Field(default_factory=list)
    sort: SortMode = "x"
    limit: int | None = None
    title: str = ""


class ChartPoint(BaseModel):
    id: str
    x: str | float
    y: float | None = None
    series: str | None = None
    label: str
    # The value as the source stores it, so a point marked on the chart can be
    # turned back into a filter that matches exactly.
    x_raw: str = ""

    @property
    def filter_value(self) -> str:
        """What a marked point filters on: the reader's spelling, which also matches.

        Filtering compares canonical keys, so the display value is just as exact,
        and it keeps the chip and any generated DAX in the file's own casing.
        """
        return self.x if isinstance(self.x, str) else self.x_raw


class ChartResult(BaseModel):
    """Everything the chat bubble needs to draw one chart and explain it."""

    chart_id: str
    spec: ChartSpec
    points: list[ChartPoint] = Field(default_factory=list)
    series_names: list[str] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    source_kind: ChartSourceKind = ChartSourceKind.DATASET
    source_name: str = ""
    dax: str | None = None
    understanding: str = ""
    explanation: str = ""
    warning: str | None = None


class ChartOutcome(BaseModel):
    """Either a built chart or a plain-language reason there is not one."""

    chart: ChartResult | None = None
    note: str | None = None


class ColumnInfo(BaseModel):
    """What the builder knows about one column before it parses a sentence."""

    name: str
    semantic_type: str = "categorical"
    dtype: str = "object"
    values: list[str] = Field(default_factory=list)
    table: str | None = None
    qualified: str | None = None

    @property
    def reference(self) -> str:
        return self.qualified or self.name


class BuildChartRequest(BaseModel):
    project_id: str
    message: str
    dataset_id: str | None = None
    workspace_id: str | None = None
    powerbi_dataset_id: str | None = None


class ChartSelection(BaseModel):
    """Points the reader marked on an existing chart."""

    chart_id: str
    point_ids: list[str] = Field(default_factory=list)
    intent: Literal["exclude", "include", "focus"] = "exclude"
    message: str = ""


class EditChartRequest(BaseModel):
    message: str = Field(min_length=1)


class KindChangeRequest(BaseModel):
    kind: ChartKind


class ChartEditResult(BaseModel):
    chart: ChartResult
    changes: list[str] = Field(default_factory=list)
