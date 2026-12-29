import { useParams, Outlet, NavLink, useNavigate } from 'react-router-dom';
import { Database, BarChart3, FileText, Upload, Trash2, ArrowLeft } from 'lucide-react';
import { useProject, useDeleteProject } from '../hooks/useProjects';
import { Spinner } from '@/components/ui/Spinner';
import { Button } from '@/components/ui/Button';
import { cn } from '@/utils/cn';

export function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const { data: project, isLoading } = useProject(projectId!);
  const deleteProject = useDeleteProject();

  if (isLoading) {
    return <div className="flex justify-center p-12"><Spinner size="lg" /></div>;
  }

  if (!project) {
    return <div className="text-center p-12 text-slate-400">Project not found.</div>;
  }

  const handleDelete = async () => {
    if (window.confirm('Are you sure you want to delete this project? All associated data will be lost.')) {
      await deleteProject.mutateAsync(project.id);
      navigate('/projects');
    }
  };

  return (
    <div className="flex flex-col h-full overflow-hidden space-y-6">
      <div className="shrink-0">
        <Button variant="ghost" size="sm" onClick={() => navigate('/projects')} className="mb-4 text-slate-400">
          <ArrowLeft className="w-4 h-4 mr-2" /> Back to Projects
        </Button>
        
        <div className="flex justify-between items-start">
          <div>
            <h1 className="text-2xl font-bold text-slate-100 mb-2">{project.name}</h1>
            <p className="text-sm text-slate-300 max-w-3xl">{project.description}</p>
          </div>
          <Button variant="danger" size="sm" onClick={handleDelete} isLoading={deleteProject.isPending} leftIcon={<Trash2 className="w-4 h-4" />}>
            Delete
          </Button>
        </div>
      </div>

      <div className="shrink-0 border-b border-slate-800">
        <nav className="flex gap-6">
          <NavLink
            to={`/projects/${projectId}/upload`}
            className={({ isActive }) =>
              cn('flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition-colors',
                isActive ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
              )
            }
          >
            <Upload className="w-4 h-4" /> Upload
          </NavLink>
          <NavLink
            to={`/projects/${projectId}/dataset`}
            className={({ isActive }) =>
              cn('flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition-colors',
                isActive ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
              )
            }
          >
            <Database className="w-4 h-4" /> Dataset
          </NavLink>
          <NavLink
            to={`/projects/${projectId}/analysis`}
            className={({ isActive }) =>
              cn('flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition-colors',
                isActive ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
              )
            }
          >
            <BarChart3 className="w-4 h-4" /> Analysis
          </NavLink>
          <NavLink
            to={`/projects/${projectId}/report`}
            className={({ isActive }) =>
              cn('flex items-center gap-2 pb-3 text-sm font-medium border-b-2 transition-colors',
                isActive ? 'border-indigo-500 text-indigo-400' : 'border-transparent text-slate-400 hover:text-slate-200'
              )
            }
          >
            <FileText className="w-4 h-4" /> Report
          </NavLink>
        </nav>
      </div>

      <div className="flex-1 overflow-y-auto">
        <Outlet />
      </div>
    </div>
  );
}
