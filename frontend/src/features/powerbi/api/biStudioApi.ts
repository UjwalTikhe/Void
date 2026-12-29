import { api } from '@/lib/axios';

export type BIChartKind = 'bar' | 'line' | 'area' | 'scatter' | 'pie' | 'histogram' | 'table';
export type BIAggregateKind = 'count' | 'sum' | 'mean' | 'median' | 'min' | 'max' | 'none';
export type BISortKind = 'x' | 'value_desc' | 'value_asc';

export interface BISelection {
  chart_kind: string;
  x_col: string;
  y_col?: string | null;
  aggregate: string;
  point_labels: string[];
  row_indices: number[];
}

export interface BIChartRequest {
  kind: BIChartKind;
  x_col: string;
  y_col?: string | null;
  aggregate: BIAggregateKind;
  sort: BISortKind;
  limit?: number | null;
}

export interface BIChartPoint {
  id: string;
  label: string;
  x: string | number;
  y: number;
  row_indices: number[];
}

export interface BIChartResponse {
  kind: BIChartKind;
  title: string;
  x_col: string;
  y_col?: string | null;
  aggregate: BIAggregateKind;
  points: BIChartPoint[];
  total_rows: number;
  truncated: boolean;
  warning?: string | null;
}

export interface BIStateResponse {
  dataset_id: string;
  filename: string;
  row_count: number;
  column_count: number;
  missing_percentage: number;
  duplicate_rows: number;
  columns: string[];
  numeric_columns: string[];
  categorical_columns: string[];
  can_undo: boolean;
  can_redo: boolean;
  undo_count: number;
  audit_log: string[];
  preview_rows: Record<string, unknown>[];
}

export interface BIMutateResponse {
  ok: boolean;
  changed: boolean;
  action: string;
  summary: string;
  state: BIStateResponse;
}

export const biStudioApi = {
  getState: async (datasetId: string): Promise<BIStateResponse> => {
    const res = await api.get<BIStateResponse>(`/bi-studio/${datasetId}/state`);
    return res.data;
  },

  buildChart: async (datasetId: string, body: BIChartRequest): Promise<BIChartResponse> => {
    const res = await api.post<BIChartResponse>(`/bi-studio/${datasetId}/chart`, body);
    return res.data;
  },

  mutate: async (
    datasetId: string,
    command: string,
    selection: BISelection | null,
  ): Promise<BIMutateResponse> => {
    const res = await api.post<BIMutateResponse>(`/bi-studio/${datasetId}/mutate`, {
      command,
      selection,
    });
    return res.data;
  },

  undo: async (datasetId: string): Promise<BIMutateResponse> => {
    const res = await api.post<BIMutateResponse>(`/bi-studio/${datasetId}/undo`);
    return res.data;
  },

  redo: async (datasetId: string): Promise<BIMutateResponse> => {
    const res = await api.post<BIMutateResponse>(`/bi-studio/${datasetId}/redo`);
    return res.data;
  },

  reset: async (datasetId: string): Promise<BIMutateResponse> => {
    const res = await api.post<BIMutateResponse>(`/bi-studio/${datasetId}/reset`);
    return res.data;
  },

  downloadCleanCsv: async (datasetId: string, filename: string): Promise<void> => {
    const res = await api.get(`/bi-studio/${datasetId}/export`, { responseType: 'blob' });
    const url = URL.createObjectURL(res.data as Blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename.replace(/\.[^.]+$/, '') + '_clean.csv';
    link.click();
    URL.revokeObjectURL(url);
  },
};
