import { api } from '@/lib/axios';
import { AnalysisResult, RunAnalysisResponse } from '../types/analysis.types';

export const analysisApi = {
  runDecisionAnalysis: async (
    projectId: string,
    datasetId: string,
    targetColumn?: string | null,
    requirement?: string
  ) => {
    const response = await api.post<RunAnalysisResponse>('/analysis/decision', {
      project_id: projectId,
      dataset_id: datasetId,
      target_column: targetColumn ?? null,
      requirement: requirement ?? '',
    });
    return response.data;
  },

  getDecisionResult: async (datasetId: string) => {
    const response = await api.get<AnalysisResult>(`/analysis/datasets/${datasetId}/result`);
    return response.data;
  },
};
