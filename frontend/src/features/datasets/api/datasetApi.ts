import { api } from '@/lib/axios';
import { Dataset, DatasetProfile, TaskStatus } from '../types/dataset.types';

export const datasetApi = {
  uploadDataset: async (
    file: File, 
    projectId: string, 
    selectedSheet?: string,
    onUploadProgress?: (progressEvent: any) => void
  ) => {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('project_id', projectId);
    if (selectedSheet) {
      formData.append('selected_sheet', selectedSheet);
    }

    const response = await api.post<Dataset>('/datasets/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
      timeout: 300000 // 5 minutes timeout for large files
    });
    return response.data;
  },

  triggerAnalysis: async (projectId: string, datasetId: string) => {
    const response = await api.post<{ task_id: string; dataset_id: string }>('/analysis/', {
      project_id: projectId,
      dataset_id: datasetId
    });
    return response.data;
  },

  getDataset: async (datasetId: string) => {
    const response = await api.get<Dataset>(`/datasets/${datasetId}`);
    return response.data;
  },

  getDatasetsByProject: async (projectId: string) => {
    const response = await api.get<Dataset[]>(`/projects/${projectId}/datasets`);
    // The endpoint returns oldest-first; callers want the most recent upload first.
    return [...response.data].sort(
      (a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()
    );
  },

  getDatasetProfile: async (datasetId: string) => {
    const response = await api.get<DatasetProfile>(`/datasets/${datasetId}/profile`);
    return response.data;
  },

  getDatasetPreview: async (datasetId: string) => {
    const response = await api.get<{columns: string[], data: any[]}>(`/datasets/${datasetId}/preview`);
    return response.data;
  },

  getTaskStatus: async (taskId: string) => {
    const response = await api.get<TaskStatus>(`/tasks/${taskId}`);
    return response.data;
  },

  deleteDataset: async (datasetId: string) => {
    await api.delete(`/datasets/${datasetId}`);
  }
};
