export interface PowerBIStatus {
  configured: boolean;
  connected: boolean;
  missing_env_vars: string[];
  setup_hint: string | null;
  redirect_uri: string;
  scope_hint: string;
  account: string | null;
  tenant_id: string | null;
  scope: string | null;
  expires_at: string | null;
  needs_reconnect: boolean;
}

export interface AuthorizeResponse {
  authorization_url: string;
  expires_in_seconds: number;
}

export interface PowerBIWorkspace {
  id: string;
  name: string;
  type: string | null;
  is_read_only: boolean;
  is_on_dedicated_capacity: boolean | null;
}

export interface PowerBIDataset {
  id: string;
  name: string;
  configured_by: string | null;
  add_rows_api_enabled: boolean;
  tables: string[];
}

export interface PowerBIReport {
  id: string;
  name: string;
  web_url: string | null;
  dataset_id: string | null;
}

export interface PowerBIColumn {
  name: string;
  data_type: string | null;
}

export interface PowerBITable {
  name: string;
  columns: PowerBIColumn[];
}

export interface PowerBIDatasetSchema {
  dataset_id: string;
  dataset_name: string | null;
  tables: PowerBITable[];
  truncated: boolean;
}

export interface PowerBIQueryResult {
  rows: Record<string, unknown>[];
  row_count: number;
  dax: string;
}
