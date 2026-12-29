import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { projectsApi } from '../api/projectsApi';
import { CreateProjectData } from '../types/project.types';
import { getApiErrorMessage } from '@/lib/apiError';
import { toast } from 'sonner';

export const projectKeys = {
  all: ['projects'] as const,
  lists: () => [...projectKeys.all, 'list'] as const,
  detail: (id: string) => [...projectKeys.all, 'detail', id] as const,
};

export function useProjects() {
  return useQuery({
    queryKey: projectKeys.lists(),
    queryFn: projectsApi.getProjects,
  });
}

export function useWorkspaceStats() {
  return useQuery({
    queryKey: [...projectKeys.all, 'stats'] as const,
    queryFn: projectsApi.getStats,
    // Counts change from other pages (upload, analysis), so refetch on every visit.
    refetchOnMount: 'always',
  });
}

export function useProject(id: string) {
  return useQuery({
    queryKey: projectKeys.detail(id),
    queryFn: () => projectsApi.getProject(id),
    enabled: !!id,
  });
}

export function useCreateProject() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (data: CreateProjectData) => projectsApi.createProject(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.lists() });
      toast.success('Project created successfully');
    },
    onError: (error: any) => {
      toast.error(getApiErrorMessage(error, 'Failed to create project'));
    }
  });
}

export function useDeleteProject() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (id: string) => projectsApi.deleteProject(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: projectKeys.lists() });
      toast.success('Project deleted successfully');
    },
    onError: (error: any) => {
      toast.error(getApiErrorMessage(error, 'Failed to delete project'));
    }
  });
}
