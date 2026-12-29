import { api } from '@/lib/axios';
import type {
  AuthorizeResponse,
  PowerBIDataset,
  PowerBIDatasetSchema,
  PowerBIQueryResult,
  PowerBIReport,
  PowerBIStatus,
  PowerBIWorkspace,
} from '../types/powerbi.types';

export const powerbiApi = {
  getStatus: async () => (await api.get<PowerBIStatus>('/powerbi/status')).data,

  getAuthorizationUrl: async () => (await api.get<AuthorizeResponse>('/powerbi/authorize')).data,

  disconnect: async () => {
    await api.post('/powerbi/disconnect');
  },

  listWorkspaces: async () => (await api.get<PowerBIWorkspace[]>('/powerbi/workspaces')).data,

  listDatasets: async (workspaceId: string) =>
    (await api.get<PowerBIDataset[]>(`/powerbi/workspaces/${workspaceId}/datasets`)).data,

  listReports: async (workspaceId: string) =>
    (await api.get<PowerBIReport[]>(`/powerbi/workspaces/${workspaceId}/reports`)).data,

  getSchema: async (workspaceId: string, datasetId: string) =>
    (await api.get<PowerBIDatasetSchema>(`/powerbi/workspaces/${workspaceId}/datasets/${datasetId}/schema`)).data,

  runQuery: async (workspaceId: string, datasetId: string, dax: string) =>
    (
      await api.post<PowerBIQueryResult>(`/powerbi/workspaces/${workspaceId}/datasets/${datasetId}/query`, { dax })
    ).data,
};
