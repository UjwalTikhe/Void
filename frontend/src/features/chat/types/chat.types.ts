import type { ChartResult, ChartSelection } from '@/features/charts/types/chart.types';

export interface ChatAttachment {
  filename: string;
  format: 'csv' | 'xlsx';
  row_count: number;
  /** Absent on exports written before the column count was recorded. */
  column_count?: number;
  download_url: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  timestamp: string;
  grounded?: boolean;
  citations?: string[];
  /** The chart the assistant drew for this turn, kept so history redraws it. */
  chart?: ChartResult | null;
  chart_note?: string | null;
  attachment?: ChatAttachment | null;
  /** True while the answer is still arriving, so the bubble can show progress. */
  streaming?: boolean;
  status?: string;
  /** Follow-up suggestion chips. */
  suggestions?: string[];
}

export interface ChatResponse {
  message: string;
  role: 'assistant';
  grounded: boolean;
  citations: string[];
  conversation_id: string;
  chart: ChartResult | null;
  chart_note: string | null;
  attachment: ChatAttachment | null;
  suggestions: string[];
}

export interface SendMessageInput {
  message: string;
  datasetId?: string;
  chartId?: string;
  selection?: ChartSelection;
  workspaceId?: string;
  powerbiDatasetId?: string;
}

/** The turn as it happens: stages, the chart, sentences, then the verified reply. */
export type ChatStreamEvent =
  | { type: 'status'; label: string }
  | { type: 'chart'; chart: ChartResult | null; chart_note: string | null }
  | { type: 'token'; text: string }
  | ({ type: 'done' } & ChatResponse)
  | { type: 'error'; message: string };

export interface StreamHandlers {
  onStatus: (label: string) => void;
  onChart: (chart: ChartResult | null, note: string | null) => void;
  onToken: (text: string) => void;
}
