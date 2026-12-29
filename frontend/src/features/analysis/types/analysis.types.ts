export type Severity = 'critical' | 'warning' | 'info';

export interface QualityIssue {
  check: string;
  severity: Severity;
  title: string;
  message: string;
  columns: string[];
  evidence?: Record<string, unknown>;
}

export interface FairnessFinding {
  attribute: string;
  finding_type: 'representation' | 'outcome' | 'missingness';
  message: string;
  metric?: number | null;
}

export interface QualityReport {
  dataset_id: string;
  row_count: number;
  column_count: number;
  overall_score: number;
  issues: QualityIssue[];
  fairness: FairnessFinding[];
  sensitive_attributes: string[];
}

export interface TargetCandidate {
  column: string;
  problem_type: string;
  score: number;
  reasons: string[];
}

export interface Intent {
  problem_type: string;
  target_column: string | null;
  priority: string;
  goal_statement: string;
  constraints: string[];
  domain_hints: string[];
}

export interface ProblemStatement {
  problem_type: string;
  title: string;
  description: string;
  severity: Severity;
  evidence_columns: string[];
  affects: string;
}

export interface PreprocessingStep {
  order: number;
  action: string;
  title: string;
  columns: string[];
  params: Record<string, unknown>;
  rationale: string;
  addresses: string;
}

export interface PreprocessingPlan {
  steps: PreprocessingStep[];
}

export interface PreviewResult {
  steps_applied: string[];
  rows_before: number;
  rows_after: number;
  columns_before: number;
  columns_after: number;
  dropped_columns: string[];
  added_columns: string[];
  sample_before: Record<string, unknown>[];
  sample_after: Record<string, unknown>[];
}

export interface Recommendation {
  algorithm_id: string;
  name: string;
  category: string;
  match_score: number;
  reasons: string[];
  caveats: string[];
  required_preprocessing: string[];
}

export interface ScenarioResult {
  scenario: string;
  priority: string;
  top: Recommendation;
}

export interface SensitivityResult {
  baseline_top_id: string;
  baseline_top_name: string;
  scenarios: ScenarioResult[];
  stability: 'stable' | 'moderate' | 'volatile';
  message: string;
}

export interface AnalysisResult {
  id?: string;
  dataset_id: string;
  project_id: string;
  status: 'running' | 'completed' | 'failed';
  requirement: string;
  target_column: string | null;
  problem_type: string | null;
  intent: Intent | null;
  quality: QualityReport | null;
  target_candidates: TargetCandidate[];
  suggested_target: string | null;
  suggested_problem_type: string | null;
  problems: ProblemStatement[];
  preprocessing_plan: PreprocessingPlan | null;
  preprocessing_preview: PreviewResult | null;
  recommendations: Recommendation[];
  sensitivity: SensitivityResult | null;
  error: string | null;
  engine_version: string;
  created_at?: string;
}

export interface RunAnalysisResponse {
  task_id: string;
  analysis_id: string;
}
