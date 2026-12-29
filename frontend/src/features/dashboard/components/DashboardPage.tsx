import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { useProjects, useWorkspaceStats } from '@/features/projects/hooks/useProjects';
import { CreateProjectModal } from '@/features/projects/components/CreateProjectModal';
import { FolderKanban, Database, BarChart3, Plus } from 'lucide-react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Button } from '@/components/ui/Button';
import { Spinner } from '@/components/ui/Spinner';

export function DashboardPage() {
  const { user } = useAuth();
  const { data: projects, isLoading } = useProjects();
  const stats = useWorkspaceStats();
  const [isModalOpen, setIsModalOpen] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Welcome back, {user?.full_name}</h1>
          <p className="text-slate-400 mt-1">Here's an overview of your data science projects.</p>
        </div>
        <div className="flex gap-3">
          <Button onClick={() => setIsModalOpen(true)} leftIcon={<Plus className="w-4 h-4" />}>
            New Project
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card>
          <CardContent className="p-6 flex items-center gap-4">
            <div className="w-12 h-12 bg-indigo-500/10 rounded-xl flex items-center justify-center text-indigo-400">
              <FolderKanban className="w-6 h-6" />
            </div>
            <div>
              <p className="text-sm font-medium text-slate-400">Total Projects</p>
              <p className="text-2xl font-bold text-slate-100">
                {stats.isLoading ? '—' : stats.data?.total_projects ?? 0}
              </p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-6 flex items-center gap-4">
            <div className="w-12 h-12 bg-emerald-500/10 rounded-xl flex items-center justify-center text-emerald-400">
              <Database className="w-6 h-6" />
            </div>
            <div>
              <p className="text-sm font-medium text-slate-400">Total Datasets</p>
              <p className="text-2xl font-bold text-slate-100">
                {stats.isLoading ? '—' : stats.data?.total_datasets ?? 0}
              </p>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-6 flex items-center gap-4">
            <div className="w-12 h-12 bg-purple-500/10 rounded-xl flex items-center justify-center text-purple-400">
              <BarChart3 className="w-6 h-6" />
            </div>
            <div>
              <p className="text-sm font-medium text-slate-400">Recent Analyses</p>
              <p className="text-2xl font-bold text-slate-100">
                {stats.isLoading ? '—' : stats.data?.completed_analyses ?? 0}
              </p>
            </div>
          </CardContent>
        </Card>
      </div>

      <h2 className="text-lg font-semibold text-slate-100 mt-8 mb-4">Recent Projects</h2>
      {isLoading ? (
        <div className="flex justify-center p-12"><Spinner size="lg" /></div>
      ) : !projects || projects.length === 0 ? (
        <Card>
          <CardContent className="p-12 text-center">
            <FolderKanban className="w-10 h-10 text-slate-600 mx-auto mb-3" />
            <p className="text-slate-300 font-medium">No projects yet</p>
            <p className="text-sm text-slate-500 mt-1 mb-4">Create your first project to start uploading datasets and running analyses.</p>
            <Button onClick={() => setIsModalOpen(true)} leftIcon={<Plus className="w-4 h-4" />}>
              New Project
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {projects.slice(0, 6).map((project) => (
            <Link
              key={project.id}
              to={`/projects/${project.id}`}
              className="group block rounded-xl border border-slate-800 bg-slate-900/50 shadow-sm hover:border-indigo-500/50 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <CardHeader className="pb-3">
                <CardTitle className="text-base group-hover:text-indigo-400 transition-colors line-clamp-1">{project.name}</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-slate-400 line-clamp-2 mb-4">
                  {project.description || 'No description provided.'}
                </p>
                <p className="text-xs text-slate-500">
                  Created {new Date(project.created_at).toLocaleDateString()}
                </p>
              </CardContent>
            </Link>
          ))}
        </div>
      )}

      <CreateProjectModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} />
    </div>
  );
}
