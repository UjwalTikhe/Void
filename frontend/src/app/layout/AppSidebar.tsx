import { useState } from 'react';
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  FolderKanban,
  Database,
  BarChart3,
  FileText,
  Settings,
  Upload,
  Plus,
  LogOut,
  MessageSquareText,
} from 'lucide-react';
import { cn } from '@/utils/cn';
import { BrandLogo } from './BrandLogo';
import { useTheme } from '@/context/ThemeContext';
import { useLayoutStore } from '@/stores/useLayoutStore';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { useProjects } from '@/features/projects/hooks/useProjects';
import { CreateProjectModal } from '@/features/projects/components/CreateProjectModal';
import type { Project } from '@/features/projects/types/project.types';

const ROW = 'flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-left transition-colors';

function initialsOf(user: { full_name?: string; email?: string } | null): string {
  const name = user?.full_name?.trim();
  if (name) {
    return name
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? '')
      .join('');
  }
  return (user?.email?.[0] ?? 'U').toUpperCase();
}

function projectSubtitle(project: Project): string {
  const description = project.description?.trim();
  if (description) return description;
  return `Created ${new Date(project.created_at).toLocaleDateString()}`;
}

export function AppSidebar() {
  const location = useLocation();
  const navigate = useNavigate();
  const { effectiveTheme } = useTheme();
  const { isAiPanelOpen, toggleAiPanel } = useLayoutStore();
  const { user, logout } = useAuth();
  const { data: projects } = useProjects();
  const [isCreateOpen, setIsCreateOpen] = useState(false);

  const segments = location.pathname.split('/');
  const isProjectRoute = segments[1] === 'projects' && segments.length > 2;
  const projectId = isProjectRoute ? segments[2] : null;

  const t =
    effectiveTheme === 'dark'
      ? {
          container: 'bg-slate-900',
          divider: 'border-slate-800',
          text: 'text-slate-100',
          row: 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200',
          rowActive: 'bg-slate-800 text-slate-100',
          sub: 'text-slate-500',
          rule: 'border-slate-800',
          avatar: 'bg-slate-700 text-slate-200',
        }
      : {
          container: 'bg-white',
          divider: 'border-gray-200',
          text: 'text-gray-900',
          row: 'text-gray-600 hover:bg-gray-100 hover:text-gray-900',
          rowActive: 'bg-gray-200/70 text-gray-900',
          sub: 'text-gray-500',
          rule: 'border-gray-200',
          avatar: 'bg-gray-200 text-gray-700',
        };

  const pages = [
    { key: 'upload', label: 'Upload Data', icon: Upload },
    { key: 'dataset', label: 'Dataset', icon: Database },
    { key: 'analysis', label: 'Analysis', icon: BarChart3 },
    { key: 'report', label: 'Report', icon: FileText },
  ];
  const pageActive = (key: string) =>
    key === 'upload'
      ? location.pathname === `/projects/${projectId}` || location.pathname.endsWith('/upload')
      : location.pathname.endsWith(`/${key}`);

  return (
    <div className={`flex h-full flex-col ${t.container}`}>
      <div className="flex items-center gap-3 px-4 pb-3 pt-4">
        <BrandLogo className="h-7 w-7" />
        <span className={`text-sm font-semibold tracking-tight ${t.text}`}>DataMentor AI</span>
      </div>

      <div className="space-y-1 px-3 pb-2">
        <button type="button" onClick={() => setIsCreateOpen(true)} className={cn(ROW, t.row)}>
          <Plus className="h-4 w-4" />
          New Project
        </button>
        <NavLink to="/" end className={({ isActive }) => cn(ROW, isActive ? t.rowActive : t.row)}>
          <LayoutDashboard className="h-4 w-4" />
          Dashboard
        </NavLink>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 pb-3">
        <div className={`px-3 pb-1 pt-3 text-xs ${t.sub}`}>Projects</div>
        {!projects || projects.length === 0 ? (
          <p className={`px-3 py-1 text-xs ${t.sub}`}>No projects yet</p>
        ) : (
          <div className="space-y-1">
            {projects.map((project) => {
              const selected = project.id === projectId;
              return (
                <div key={project.id}>
                  <NavLink
                    to={`/projects/${project.id}`}
                    className={cn(ROW, 'items-start', selected ? t.rowActive : t.row)}
                  >
                    <FolderKanban className="mt-0.5 h-4 w-4 shrink-0" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{project.name}</span>
                      <span className={`block truncate text-xs ${t.sub}`}>
                        {projectSubtitle(project)}
                      </span>
                    </span>
                  </NavLink>
                  {selected && (
                    <div className={`ml-5 mt-1 space-y-0.5 border-l pl-3 ${t.rule}`}>
                      {pages.map((page) => (
                        <Link
                          key={page.key}
                          to={`/projects/${project.id}/${page.key}`}
                          className={cn(ROW, 'py-1.5', pageActive(page.key) ? t.rowActive : t.row)}
                        >
                          <page.icon className="h-4 w-4" />
                          {page.label}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </nav>

      <div className={`space-y-1 border-t px-3 py-2 ${t.divider}`}>
        <NavLink to="/powerbi" className={({ isActive }) => cn(ROW, isActive ? t.rowActive : t.row)}>
          <BarChart3 className="h-4 w-4" />
          BI Studio
        </NavLink>
        <NavLink to="/settings" className={({ isActive }) => cn(ROW, isActive ? t.rowActive : t.row)}>
          <Settings className="h-4 w-4" />
          Settings
        </NavLink>
        <button
          type="button"
          onClick={toggleAiPanel}
          className={cn(ROW, isAiPanelOpen ? t.rowActive : t.row)}
        >
          <MessageSquareText className="h-4 w-4" />
          Assistant
        </button>
      </div>

      <div className={`border-t px-3 py-3 ${t.divider}`}>
        <div className="flex items-center gap-3 px-1">
          <div
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold ${t.avatar}`}
          >
            {initialsOf(user)}
          </div>
          <div className="min-w-0 flex-1">
            <p className={`truncate text-sm ${t.text}`}>{user?.full_name || 'Signed in'}</p>
            <p className={`truncate text-xs ${t.sub}`}>{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={() => {
              logout();
              navigate('/');
            }}
            className={cn('rounded-md p-1.5', t.row)}
            title="Sign out"
            aria-label="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>

      <CreateProjectModal isOpen={isCreateOpen} onClose={() => setIsCreateOpen(false)} />
    </div>
  );
}
