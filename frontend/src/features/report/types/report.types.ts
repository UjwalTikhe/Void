export type ReportTone = 'neutral' | 'info' | 'good' | 'warn' | 'bad';

export interface MetricItem {
  label: string;
  value: string;
  hint?: string | null;
}

export interface ReportItem {
  title: string;
  body?: string | null;
  chips: string[];
  tone: ReportTone;
  meta?: string | null;
}

export interface ReportTable {
  columns: string[];
  rows: string[][];
}

export interface ReportSection {
  id: string;
  title: string;
  lead?: string | null;
  paragraphs: string[];
  metrics: MetricItem[];
  table?: ReportTable | null;
  items: ReportItem[];
  note?: string | null;
}

export interface ComposedReport {
  title: string;
  project_name: string;
  dataset_name: string;
  generated_at: string;
  engine_version: string;
  target_column?: string | null;
  problem_type?: string | null;
  sections: ReportSection[];
}

export type ReportExportFormat = 'markdown' | 'html';
