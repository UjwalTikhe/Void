export interface Dataset {
  id: string;
  project_id: string;
  filename: string;
  original_filename: string;
  file_size: number;
  file_type: string;
  mime_type: string;
  storage_path: string;
  row_count: number | null;
  column_count: number | null;
  selected_sheet: string | null;
  upload_status: string;
  dataset_hash: string | null;
  created_at: string;
  updated_at: string;
}

export interface NumericalStats {
  min: number | null;
  max: number | null;
  mean: number | null;
  median: number | null;
  std: number | null;
  q25: number | null;
  q50: number | null;
  q75: number | null;
  skewness: number | null;
  kurtosis: number | null;
  zero_count: number;
  negative_count: number;
  outlier_count: number;
}

export interface TopCategory {
  value: string;
  count: number;
  percentage: number;
}

export interface CategoricalStats {
  category_count: number;
  top_categories: TopCategory[];
  is_high_cardinality: boolean;
}

export interface DatetimeStats {
  min_date: string | null;
  max_date: string | null;
  date_range_days: number | null;
}

export interface ColumnProfile {
  name: string;
  dtype: string;
  inferred_semantic_type: string;
  unique_count: number;
  missing_count: number;
  missing_percentage: number;
  sample_values: unknown[];
  numerical_stats: NumericalStats | null;
  categorical_stats: CategoricalStats | null;
  datetime_stats: DatetimeStats | null;
}

export interface DatasetProfile {
  id?: string;
  dataset_id: string;
  row_count: number;
  column_count: number;
  numerical_count: number;
  categorical_count: number;
  datetime_count: number;
  boolean_count: number;
  text_count: number;
  missing_cells_total: number;
  missing_cells_percentage: number;
  duplicate_rows: number;
  duplicate_percentage: number;
  memory_usage_bytes: number;
  columns: ColumnProfile[];
  correlation_matrix: Record<string, Record<string, number>> | null;
  profiling_duration_seconds: number;
  engine_version: string;
  created_at?: string;
}

export interface TaskStatus {
  task_id: string;
  status: 'PENDING' | 'STARTED' | 'PROGRESS' | 'SUCCESS' | 'FAILURE';
  progress: { percent: number; message: string } | null;
  result: unknown | null;
  error: string | null;
}
