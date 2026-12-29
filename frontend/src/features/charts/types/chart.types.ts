export type ChartKind = 'bar' | 'line' | 'area' | 'scatter' | 'pie' | 'table';
export type ChartSourceKind = 'dataset' | 'powerbi';
export type Aggregate = 'sum' | 'mean' | 'count' | 'min' | 'max' | 'none';
export type FilterOp = 'in' | 'not_in' | 'gt' | 'gte' | 'lt' | 'lte' | 'between' | 'not_between';
export type SortMode = 'x' | 'value_desc' | 'value_asc' | 'none';
export type FilterOrigin = 'chat' | 'chart';
export type SelectionIntent = 'exclude' | 'include' | 'focus';

export interface ChartField {
  name: string;
  column: string;
  table: string | null;
  semantic_type: string;
}

export interface ChartFilter {
  field: ChartField;
  op: FilterOp;
  values: string[];
  lower: string | null;
  upper: string | null;
  label: string;
  origin: FilterOrigin;
}

export interface ChartSpec {
  kind: ChartKind;
  x: ChartField;
  y: ChartField | null;
  aggregate: Aggregate;
  series: ChartField | null;
  filters: ChartFilter[];
  sort: SortMode;
  limit: number | null;
  title: string;
}

export interface ChartPoint {
  id: string;
  x: string | number;
  y: number | null;
  series: string | null;
  label: string;
  x_raw: string;
}

export interface ChartResult {
  chart_id: string;
  spec: ChartSpec;
  points: ChartPoint[];
  series_names: string[];
  row_count: number;
  truncated: boolean;
  source_kind: ChartSourceKind;
  source_name: string;
  dax: string | null;
  understanding: string;
  explanation: string;
  warning: string | null;
}

export interface ChartEditResult {
  chart: ChartResult;
  changes: string[];
}

export interface ChartSelection {
  chart_id: string;
  point_ids: string[];
  intent: SelectionIntent;
  message?: string;
}

export const CHART_KIND_LABELS: Record<ChartKind, string> = {
  bar: 'Bar',
  line: 'Line',
  area: 'Area',
  scatter: 'Scatter',
  pie: 'Pie',
  table: 'Table',
};
