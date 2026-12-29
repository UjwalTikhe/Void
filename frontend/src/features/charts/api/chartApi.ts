import { api } from '@/lib/axios';
import type { ChartKind, ChartResult } from '../types/chart.types';

/**
 * Only the two edits that need no wording: they redraw the same chart in place.
 * Everything that needs a sentence — including points marked on the chart —
 * goes through the chat endpoint so the assistant can decide and explain.
 */
export const chartApi = {
  removeFilter: async (chartId: string, index: number) =>
    (await api.delete<ChartResult>(`/charts/${chartId}/filters/${index}`)).data,

  setKind: async (chartId: string, kind: ChartKind) =>
    (await api.post<ChartResult>(`/charts/${chartId}/kind`, { kind })).data,
};
