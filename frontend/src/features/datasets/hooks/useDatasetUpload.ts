import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { datasetApi } from '../api/datasetApi';
import { getApiErrorMessage } from '@/lib/apiError';
import { toast } from 'sonner';

export interface UploadResult {
  datasetId: string;
  taskId: string;
}

export function useDatasetUpload() {
  const queryClient = useQueryClient();
  const [uploadProgress, setUploadProgress] = useState(0);

  const mutation = useMutation({
    mutationFn: async (data: { file: File; projectId: string; selectedSheet?: string }): Promise<UploadResult> => {
      const dataset = await datasetApi.uploadDataset(data.file, data.projectId, data.selectedSheet, (progressEvent) => {
        if (progressEvent.total) {
          const percentCompleted = Math.round((progressEvent.loaded * 100) / progressEvent.total);
          setUploadProgress(percentCompleted);
        }
      });
      const analysis = await datasetApi.triggerAnalysis(data.projectId, dataset.id);
      return { datasetId: dataset.id, taskId: analysis.task_id };
    },
    onSuccess: (_data, variables) => {
      setUploadProgress(0);
      queryClient.invalidateQueries({ queryKey: ['projects', 'detail', variables.projectId] });
      queryClient.invalidateQueries({ queryKey: ['datasets', 'list', variables.projectId] });
      toast.success('Dataset uploaded successfully. Profiling started.');
    },
    onError: (error: unknown) => {
      setUploadProgress(0);
      toast.error(getApiErrorMessage(error, 'Failed to upload dataset'));
    }
  });

  return {
    ...mutation,
    uploadProgress,
  };
}
