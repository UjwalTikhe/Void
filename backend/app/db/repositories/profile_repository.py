from __future__ import annotations
from pydantic import BaseModel
from app.db.base_repository import BaseMongoModel, BaseMongoRepository

class NumericalStats(BaseModel):
    min: float | None = None
    max: float | None = None
    mean: float | None = None
    median: float | None = None
    std: float | None = None
    q25: float | None = None
    q50: float | None = None
    q75: float | None = None
    skewness: float | None = None
    kurtosis: float | None = None
    zero_count: int = 0
    negative_count: int = 0
    outlier_count: int = 0

class CategoricalStats(BaseModel):
    category_count: int = 0
    top_categories: list[dict] = []  # [{"value": "X", "count": N, "percentage": P}]
    is_high_cardinality: bool = False

class DatetimeStats(BaseModel):
    min_date: str | None = None
    max_date: str | None = None
    date_range_days: int | None = None

class ColumnProfile(BaseModel):
    name: str
    dtype: str
    inferred_semantic_type: str  # numerical, categorical, datetime, boolean, text, id
    unique_count: int = 0
    missing_count: int = 0
    missing_percentage: float = 0.0
    sample_values: list = []
    numerical_stats: NumericalStats | None = None
    categorical_stats: CategoricalStats | None = None
    datetime_stats: DatetimeStats | None = None

class DatasetProfileModel(BaseMongoModel):
    dataset_id: str
    row_count: int
    column_count: int
    numerical_count: int = 0
    categorical_count: int = 0
    datetime_count: int = 0
    boolean_count: int = 0
    text_count: int = 0
    missing_cells_total: int = 0
    missing_cells_percentage: float = 0.0
    duplicate_rows: int = 0
    duplicate_percentage: float = 0.0
    memory_usage_bytes: int = 0
    columns: list[ColumnProfile] = []
    correlation_matrix: dict | None = None  # {"col1": {"col2": 0.95, ...}}
    profiling_duration_seconds: float = 0.0
    engine_version: str = "1.0.0"

class ProfileRepository(BaseMongoRepository[DatasetProfileModel]):
    def __init__(self, db):
        super().__init__(db, "profiles", DatasetProfileModel)
        
    async def find_by_dataset(self, dataset_id: str) -> DatasetProfileModel | None:
        docs = await self.list({"dataset_id": dataset_id}, 0, 1)
        return docs[0] if docs else None
