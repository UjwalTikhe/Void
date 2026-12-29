import { api } from '@/lib/axios';
import { Project, CreateProjectData, WorkspaceStats } from '../types/project.types';

export const projectsApi = {
  getProjects: async () => {
    const response = await api.get<Project[]>('/projects');
    return response.data;
  },
  getStats: async () => {
    const response = await api.get<WorkspaceStats>('/projects/stats');
    return response.data;
  },
  getProject: async (id: string) => {
    const response = await api.get<Project>(`/projects/${id}`);
    return response.data;
  },
  createProject: async (data: CreateProjectData) => {
    const response = await api.post<Project>('/projects', data);
    return response.data;
  },
  updateProject: async (id: string, data: Partial<CreateProjectData>) => {
    const response = await api.put<Project>(`/projects/${id}`, data);
    return response.data;
  },
  deleteProject: async (id: string) => {
    await api.delete(`/projects/${id}`);
  }
};
