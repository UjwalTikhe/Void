export interface Project {
  id: string;
  name: string;
  description: string;
  requirement: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface CreateProjectData {
  name: string;
  description?: string;
  requirement?: string;
}

export interface WorkspaceStats {
  total_projects: number;
  total_datasets: number;
  completed_analyses: number;
}
