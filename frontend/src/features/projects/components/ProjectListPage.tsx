import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, FolderKanban } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { Spinner } from '@/components/ui/Spinner';
import { EmptyState } from '@/components/ui/EmptyState';
import { useProjects } from '../hooks/useProjects';
import { CreateProjectModal } from './CreateProjectModal';

export function ProjectListPage() {
  const { data: projects, isLoading } = useProjects();
  const [isModalOpen, setIsModalOpen] = useState(false);

  return (
    <div className="space-y-6">
      <div className="flex justify-between items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">My Projects</h1>
          <p className="text-slate-400 mt-1">Manage and organize your analytical workflows.</p>
        </div>
        <Button onClick={() => setIsModalOpen(true)} leftIcon={<Plus className="w-4 h-4" />}>
          New Project
        </Button>
      </div>

      {isLoading ? (
        <div className="flex justify-center p-12"><Spinner size="lg" /></div>
      ) : projects?.length === 0 ? (
        <EmptyState
          icon={FolderKanban}
          title="No projects yet"
          description="Create your first project to start uploading datasets and running analyses."
          action={<Button onClick={() => setIsModalOpen(true)}>Create Project</Button>}
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
          {projects?.map((project) => (
            <Link
              key={project.id}
              to={`/projects/${project.id}`}
              className="rounded-xl border border-slate-800 bg-slate-900/50 shadow-sm hover:border-indigo-500/50 transition-colors block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <CardHeader className="pb-3">
                <CardTitle className="text-lg text-indigo-400">{project.name}</CardTitle>
                <p className="text-xs text-slate-500 mt-1">
                  Created {new Date(project.created_at).toLocaleDateString()}
                </p>
              </CardHeader>
              <CardContent>
                <p className="text-sm text-slate-300 line-clamp-2 mb-4">
                  {project.description || 'No description provided.'}
                </p>
                {project.requirement && (
                  <div className="bg-slate-950/50 p-3 rounded border border-slate-800 text-xs text-slate-400 line-clamp-2 italic">
                    Goal: {project.requirement}
                  </div>
                )}
              </CardContent>
            </Link>
          ))}
        </div>
      )}

      <CreateProjectModal isOpen={isModalOpen} onClose={() => setIsModalOpen(false)} />
    </div>
  );
}
