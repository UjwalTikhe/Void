import { useEffect } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { datasetApi } from '../api/datasetApi';

const PENDING_STATUSES = new Set(['uploading', 'queued', 'profiling']);

export function useDatasetProfile(datasetId?: string, initialTaskId?: string | null) {
  const queryClient = useQueryClient();

  const metadataQuery = useQuery({
    queryKey: ['datasets', 'metadata', datasetId],
    queryFn: () => datasetApi.getDataset(datasetId!),
    enabled: !!datasetId,
  });

  const status = metadataQuery.data?.upload_status;
  const profileReady = status === 'profiled' || status === 'analyzed';

  const taskQuery = useQuery({
    queryKey: ['tasks', initialTaskId],
    queryFn: () => datasetApi.getTaskStatus(initialTaskId!),
    enabled: !!initialTaskId,
    retry: 1,
    refetchInterval: (query) => {
      const taskStatus = query.state.data?.status;
      return taskStatus === 'SUCCESS' || taskStatus === 'FAILURE' ? false : 2000;
    },
  });

  const taskStatus = taskQuery.data?.status;
  const taskDone = taskStatus === 'SUCCESS' || taskStatus === 'FAILURE';
  const taskFailed = taskStatus === 'FAILURE';

  // The dataset document is the source of truth; the task only carries progress.
  const isProfiling = !profileReady && (PENDING_STATUSES.has(status ?? '') || (!!initialTaskId && !taskDone));

  useEffect(() => {
    if (!isProfiling) return;
    const id = setInterval(() => {
      queryClient.invalidateQueries({ queryKey: ['datasets', 'metadata', datasetId] });
    }, 2000);
    return () => clearInterval(id);
  }, [isProfiling, datasetId, queryClient]);

  useEffect(() => {
    if (taskStatus === 'SUCCESS') {
      queryClient.invalidateQueries({ queryKey: ['datasets', 'metadata', datasetId] });
      queryClient.invalidateQueries({ queryKey: ['datasets', 'profile', datasetId] });
    }
  }, [taskStatus, datasetId, queryClient]);

  const profileQuery = useQuery({
    queryKey: ['datasets', 'profile', datasetId],
    queryFn: () => datasetApi.getDatasetProfile(datasetId!),
    enabled: !!datasetId && profileReady,
    retry: false,
  });

  return {
    metadata: metadataQuery.data,
    profile: profileQuery.data,
    isLoading: metadataQuery.isLoading || (profileQuery.isFetching && !isProfiling),
    isProfiling,
    profilingProgress: taskStatus === 'PROGRESS' ? (taskQuery.data?.progress?.percent ?? null) : null,
    error: taskFailed || status === 'error'
      ? new Error(taskQuery.data?.error || 'Profiling failed. Please re-upload the dataset.')
      : (profileQuery.error ?? metadataQuery.error),
  };
}
