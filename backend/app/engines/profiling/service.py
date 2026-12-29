from __future__ import annotations
import pandas as pd
import numpy as np
import json
import re
import time
from pathlib import Path
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.db.repositories.dataset_repository import DatasetRepository
from app.db.repositories.profile_repository import (
    ProfileRepository, DatasetProfileModel, ColumnProfile,
    NumericalStats, CategoricalStats, DatetimeStats
)
from app.engines.dataio import load_dataframe

_DATE_LIKE_RE = re.compile(
    r"^\s*(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|"
    r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2})",
    re.IGNORECASE,
)

class ProfilingService:
    ENGINE_VERSION = "1.0.0"
    
    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.dataset_repo = DatasetRepository(db)
        self.profile_repo = ProfileRepository(db)
        
    async def profile_dataset(
        self, dataset_id: str, df: pd.DataFrame | None = None
    ) -> DatasetProfileModel:
        start_time = time.time()
        
        # 1. Fetch dataset metadata
        dataset = await self.dataset_repo.get(dataset_id)
        if not dataset:
            raise ValueError(f"Dataset {dataset_id} not found")
            
        # 2. Load dataframe (or reuse one the caller already loaded)
        if df is None:
            df = self._load_dataframe(dataset.storage_path, dataset.file_type, dataset.selected_sheet)
        
        # 3. Compute global stats
        row_count = len(df)
        column_count = len(df.columns)
        memory_usage_bytes = df.memory_usage(deep=True).sum()
        duplicate_rows = df.duplicated().sum()
        duplicate_percentage = (duplicate_rows / row_count) * 100 if row_count > 0 else 0.0
        missing_cells_total = df.isna().sum().sum()
        missing_cells_percentage = (missing_cells_total / (row_count * column_count)) * 100 if row_count * column_count > 0 else 0.0
        
        columns = []
        numerical_cols = []
        numerical_count = categorical_count = datetime_count = boolean_count = text_count = 0
        
        # 4. Profile each column
        for col_name in df.columns:
            series = df[col_name]
            dtype = str(series.dtype)
            semantic_type = self._infer_semantic_type(series, str(col_name))
            
            unique_count = series.nunique(dropna=True)
            missing_count = series.isna().sum()
            missing_percentage = (missing_count / row_count) * 100 if row_count > 0 else 0.0
            
            # Sub-sampling for sample values (drop NA)
            sample_values = series.dropna().unique()[:5].tolist()
            if hasattr(sample_values, "item"):
                sample_values = [v.item() if hasattr(v, "item") else v for v in sample_values]
            
            col_profile = ColumnProfile(
                name=str(col_name),
                dtype=dtype,
                inferred_semantic_type=semantic_type,
                unique_count=int(unique_count),
                missing_count=int(missing_count),
                missing_percentage=float(missing_percentage),
                sample_values=sample_values
            )
            
            if semantic_type == "numerical":
                col_profile.numerical_stats = self._profile_numerical(series)
                numerical_count += 1
                numerical_cols.append(str(col_name))
            elif semantic_type == "categorical":
                col_profile.categorical_stats = self._profile_categorical(series)
                categorical_count += 1
            elif semantic_type == "datetime":
                col_profile.datetime_stats = self._profile_datetime(series)
                datetime_count += 1
            elif semantic_type == "boolean":
                boolean_count += 1
            elif semantic_type == "text":
                text_count += 1
                
            columns.append(col_profile)
            
        # 5. Compute correlation matrix
        correlation_matrix = None
        if len(numerical_cols) > 1:
            correlation_matrix = self._compute_correlation_matrix(df, numerical_cols)
            
        duration = time.time() - start_time
        
        # 6. Build DatasetProfileModel
        profile = DatasetProfileModel(
            dataset_id=dataset_id,
            row_count=row_count,
            column_count=column_count,
            numerical_count=numerical_count,
            categorical_count=categorical_count,
            datetime_count=datetime_count,
            boolean_count=boolean_count,
            text_count=text_count,
            missing_cells_total=int(missing_cells_total),
            missing_cells_percentage=float(missing_cells_percentage),
            duplicate_rows=int(duplicate_rows),
            duplicate_percentage=float(duplicate_percentage),
            memory_usage_bytes=int(memory_usage_bytes),
            columns=columns,
            correlation_matrix=correlation_matrix,
            profiling_duration_seconds=duration,
            engine_version=self.ENGINE_VERSION
        )
        
        # 7. Persist to MongoDB
        created_profile = await self.profile_repo.create(profile)
        
        # 8. Update dataset status
        await self.dataset_repo.update(dataset_id, {
            "upload_status": "profiled",
            "row_count": row_count,
            "column_count": column_count
        })
        
        return created_profile

    def _load_dataframe(self, path: str, file_type: str, sheet: str | None) -> pd.DataFrame:
        return load_dataframe(path, file_type, sheet)

    def _infer_semantic_type(self, series: pd.Series, col_name: str) -> str:
        col_lower = col_name.lower()
        if series.empty or series.isna().all():
            return "text"
            
        unique_vals = series.dropna().unique()
        unique_count = len(unique_vals)
        total_count = len(series.dropna())
        
        if unique_count == 2:
            s_set = set(str(v).lower() for v in unique_vals)
            if s_set.issubset({"0", "1", "yes", "no", "true", "false", "y", "n", "t", "f"}):
                return "boolean"
                
        if pd.api.types.is_bool_dtype(series):
            return "boolean"
            
        if col_lower == "id" or col_lower.endswith("_id") or col_lower.startswith("id_"):
            return "id"
            
        if pd.api.types.is_numeric_dtype(series):
            # Check monotonic for ID
            if series.is_monotonic_increasing and unique_count == len(series):
                return "id"
            return "numerical"
            
        if pd.api.types.is_datetime64_any_dtype(series):
            return "datetime"
            
        # Try parse dates only when values look date-like (avoids slow dateutil fallback & warnings)
        if pd.api.types.is_string_dtype(series) or pd.api.types.is_object_dtype(series):
            sample = series.dropna().head(100)
            sample_str = sample.astype(str)
            if len(sample_str) > 0 and sample_str.str.match(_DATE_LIKE_RE).mean() >= 0.6:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", UserWarning)
                    parsed = pd.to_datetime(sample, errors='coerce')
                if parsed.notna().mean() > 0.8:
                    return "datetime"
                
            # Text vs categorical
            if total_count > 0 and (unique_count / total_count) > 0.5:
                # check string length
                avg_len = series.dropna().astype(str).str.len().mean()
                if avg_len > 50:
                    return "text"
            return "categorical"
            
        return "text"

    def _profile_numerical(self, series: pd.Series) -> NumericalStats:
        s = series.dropna()
        if s.empty:
            return NumericalStats()
            
        return NumericalStats(
            min=float(s.min()),
            max=float(s.max()),
            mean=float(s.mean()),
            median=float(s.median()),
            std=float(s.std()) if len(s) > 1 else 0.0,
            q25=float(s.quantile(0.25)),
            q50=float(s.quantile(0.50)),
            q75=float(s.quantile(0.75)),
            skewness=float(s.skew()) if len(s) > 2 else 0.0,
            kurtosis=float(s.kurtosis()) if len(s) > 3 else 0.0,
            zero_count=int((s == 0).sum()),
            negative_count=int((s < 0).sum()),
            outlier_count=self._detect_outliers_iqr(s)
        )

    def _profile_categorical(self, series: pd.Series) -> CategoricalStats:
        s = series.dropna()
        if s.empty:
            return CategoricalStats()
            
        value_counts = s.value_counts()
        total = len(s)
        
        top_categories = []
        for val, count in value_counts.head(10).items():
            top_categories.append({
                "value": str(val),
                "count": int(count),
                "percentage": float((count / total) * 100)
            })
            
        return CategoricalStats(
            category_count=len(value_counts),
            top_categories=top_categories,
            is_high_cardinality=len(value_counts) > 100
        )

    def _profile_datetime(self, series: pd.Series) -> DatetimeStats:
        s = pd.to_datetime(series, errors='coerce').dropna()
        if s.empty:
            return DatetimeStats()
            
        min_d = s.min()
        max_d = s.max()
        
        return DatetimeStats(
            min_date=min_d.isoformat(),
            max_date=max_d.isoformat(),
            date_range_days=int((max_d - min_d).days)
        )

    def _detect_outliers_iqr(self, series: pd.Series) -> int:
        if len(series) < 4:
            return 0
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        return int(((series < lower_bound) | (series > upper_bound)).sum())

    def _compute_correlation_matrix(self, df: pd.DataFrame, numerical_cols: list[str]) -> dict:
        corr = df[numerical_cols].corr().to_dict()
        # Clean up NaN in correlation matrix
        cleaned_corr = {}
        for col1, row in corr.items():
            cleaned_corr[col1] = {
                col2: (float(val) if not pd.isna(val) else 0.0)
                for col2, val in row.items()
            }
        return cleaned_corr
