import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { analysisApi } from '../api/analysisApi';
import { datasetApi } from '@/features/datasets/api/datasetApi';

function isNotFound(error: unknown): boolean {
  return typeof error === 'object' && error !== null &&
    (error as { response?: { status?: number } }).response?.status === 404;
}

export function useDecisionAnalysis(projectId?: string, datasetId?: string) {
  const queryClient = useQueryClient();
  const [taskId, setTaskId] = useState<string | null>(null);

  const resultQuery = useQuery({
    queryKey: ['analysis', 'result', datasetId],
    queryFn: () => analysisApi.getDecisionResult(datasetId!),
    enabled: !!datasetId,
    retry: false,
    refetchInterval: (query) =>
      query.state.data?.status === 'running' ? 2500 : false,
  });

  const taskQuery = useQuery({
    queryKey: ['tasks', taskId],
    queryFn: () => datasetApi.getTaskStatus(taskId!),
    enabled: !!taskId,
    retry: false,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === 'SUCCESS' || status === 'FAILURE' ? false : 2000;
    },
  });

  const taskStatus = taskQuery.data?.status;
  const taskDone = taskStatus === 'SUCCESS' || taskStatus === 'FAILURE';

  useEffect(() => {
    if (taskStatus === 'SUCCESS') {
      queryClient.invalidateQueries({ queryKey: ['analysis', 'result', datasetId] });
    }
  }, [taskStatus, datasetId, queryClient]);

  const runMutation = useMutation({
    mutationFn: ({ targetColumn, requirement }: { targetColumn?: string | null; requirement?: string }) =>
      analysisApi.runDecisionAnalysis(projectId!, datasetId!, targetColumn, requirement),
    onSuccess: (data) => {
      setTaskId(data.task_id);
      queryClient.invalidateQueries({ queryKey: ['analysis', 'result', datasetId] });
    },
  });

  const runError = runMutation.error as {
    response?: { data?: { error?: { message?: string }; detail?: string } };
  } | null;
  const startError = runError
    ? new Error(
        runError.response?.data?.error?.message ||
        runError.response?.data?.detail ||
        'Could not start the analysis. Check that a dataset is uploaded and try again.'
      )
    : null;

  const result = resultQuery.data;
  const analysisSettled = !!result && result.status !== 'running';
  const isRunning = !analysisSettled && (result?.status === 'running' || (!!taskId && !taskDone));
  const taskFailed = taskStatus === 'FAILURE' || result?.status === 'failed';

  return {
    result: isNotFound(resultQuery.error) ? undefined : result,
    hasAnalysis: !isNotFound(resultQuery.error) && !!result,
    isRunning,
    progress: taskStatus === 'PROGRESS' ? (taskQuery.data?.progress?.percent ?? null) : null,
    progressMessage: taskQuery.data?.progress?.message ?? null,
    taskError: taskStatus === 'FAILURE' ? (taskQuery.data?.error ?? 'Analysis failed') : null,
    error: startError ?? (taskFailed
      ? new Error(result?.error || taskQuery.data?.error || 'Analysis failed')
      : (isNotFound(resultQuery.error) ? null : resultQuery.error)),
    runAnalysis: runMutation.mutate,
    isStarting: runMutation.isPending,
  };
}
