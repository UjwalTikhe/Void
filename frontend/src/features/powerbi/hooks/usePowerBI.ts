import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { toast } from 'sonner';
import { getApiErrorMessage } from '@/lib/apiError';
import { powerbiApi } from '../api/powerbiApi';

export const powerbiKeys = {
  all: ['powerbi'] as const,
  status: () => [...powerbiKeys.all, 'status'] as const,
  workspaces: () => [...powerbiKeys.all, 'workspaces'] as const,
  datasets: (workspaceId: string) => [...powerbiKeys.all, 'datasets', workspaceId] as const,
  reports: (workspaceId: string) => [...powerbiKeys.all, 'reports', workspaceId] as const,
  schema: (workspaceId: string, datasetId: string) => [...powerbiKeys.all, 'schema', workspaceId, datasetId] as const,
};

export function usePowerBIStatus() {
  return useQuery({
    queryKey: powerbiKeys.status(),
    queryFn: powerbiApi.getStatus,
    refetchOnMount: 'always',
  });
}

/** Sends the browser to Azure. The server builds the URL and signs the state. */
export function useConnectPowerBI() {
  return useMutation({
    mutationFn: async () => {
      const { authorization_url } = await powerbiApi.getAuthorizationUrl();
      window.location.assign(authorization_url);
    },
    onError: (error: unknown) => {
      toast.error(getApiErrorMessage(error, 'Power BI could not start the sign-in.'));
    },
  });
}

export function useDisconnectPowerBI() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: powerbiApi.disconnect,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: powerbiKeys.status() });
      queryClient.removeQueries({ queryKey: powerbiKeys.all });
      toast.success('Power BI account disconnected');
    },
    onError: (error: unknown) => {
      toast.error(getApiErrorMessage(error, 'Power BI could not be disconnected.'));
    },
  });
}

export function usePowerBIWorkspaces(enabled: boolean) {
  return useQuery({
    queryKey: powerbiKeys.workspaces(),
    queryFn: powerbiApi.listWorkspaces,
    enabled,
    retry: false,
  });
}

export function usePowerBIDatasets(workspaceId: string | null) {
  return useQuery({
    queryKey: powerbiKeys.datasets(workspaceId ?? ''),
    queryFn: () => powerbiApi.listDatasets(workspaceId!),
    enabled: !!workspaceId,
    retry: false,
  });
}

export function usePowerBIReports(workspaceId: string | null) {
  return useQuery({
    queryKey: powerbiKeys.reports(workspaceId ?? ''),
    queryFn: () => powerbiApi.listReports(workspaceId!),
    enabled: !!workspaceId,
    retry: false,
  });
}

export function usePowerBISchema(workspaceId: string | null, datasetId: string | null) {
  return useQuery({
    queryKey: powerbiKeys.schema(workspaceId ?? '', datasetId ?? ''),
    queryFn: () => powerbiApi.getSchema(workspaceId!, datasetId!),
    enabled: !!workspaceId && !!datasetId,
    retry: false,
  });
}

export function usePowerBIQuery() {
  return useMutation({
    mutationFn: ({ workspaceId, datasetId, dax }: { workspaceId: string; datasetId: string; dax: string }) =>
      powerbiApi.runQuery(workspaceId, datasetId, dax),
    onError: (error) => {
      toast.error(getApiErrorMessage(error, 'The query could not be run.'));
    },
  });
}
