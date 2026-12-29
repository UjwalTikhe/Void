import { useQuery } from '@tanstack/react-query';
import { Check, LogOut, Monitor, Moon, RefreshCw, Sun } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/Card';
import { env } from '@/config/env';
import { useTheme } from '@/context/ThemeContext';
import { useAuth } from '@/features/auth/hooks/useAuth';
import { api } from '@/lib/axios';
import { cn } from '@/utils/cn';

const HEALTH_URL = `${env.API_URL.replace(/\/api\/v1\/?$/, '')}/health`;

interface HealthResponse {
  status: string;
  version: string;
  checks: Record<string, string>;
}

interface Service {
  key: string;
  label: string;
  fixHint?: string;
  fixCommand?: string;
}

const SERVICES: Service[] = [
  { key: 'mongodb', label: 'Database', fixHint: 'Run docker-compose up -d mongodb, then restart the backend.' },
  { key: 'broker', label: 'Task queue', fixHint: 'Run docker-compose up -d redis, then restart the backend.' },
  {
    key: 'worker',
    label: 'Background worker',
    fixHint: 'Profiling and analysis stay queued until this runs. Start it in a separate terminal:',
    fixCommand: 'cd backend && .venv\\Scripts\\python.exe -m celery -A app.worker.celery_app worker --loglevel=info --pool=solo',
  },
];

function ServiceRow({ service, checks }: { service: Service; checks: Record<string, string> }) {
  const state = checks[service.key] ?? 'unknown';
  const ok = state === 'ok';
  return (
    <div className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
      <span className={`mt-1.5 w-2 h-2 rounded-full flex-shrink-0 ${ok ? 'bg-green-500' : 'bg-red-500'}`} />
      <div className="flex-1 min-w-0">
        <div className="flex items-center gap-2">
          <p className="text-sm font-medium text-slate-200">{service.label}</p>
          <Badge variant={ok ? 'success' : 'error'}>{ok ? 'Reachable' : 'Unavailable'}</Badge>
        </div>
        {ok ? (
          <p className="text-xs text-slate-500 mt-0.5">Responding normally.</p>
        ) : (
          <p className="text-xs text-slate-500 mt-1">{service.fixHint}</p>
        )}
        {!ok && service.fixCommand && (
          <code className="block mt-1 text-[11px] font-mono text-slate-400 break-all">{service.fixCommand}</code>
        )}
      </div>
    </div>
  );
}

export function SettingsPage() {
  const { user, logout } = useAuth();
  const { theme, setTheme, effectiveTheme } = useTheme();
  const health = useQuery({
    queryKey: ['system-health'],
    queryFn: async () => (await api.get<HealthResponse>(HEALTH_URL)).data,
    retry: false,
    staleTime: 10_000,
  });

  const checks = health.data?.checks ?? {};
  const unreachable = health.isError;

  const themeOptions = [
    {
      id: 'light' as const,
      label: 'Light',
      desc: 'Crisp alabaster & white daylight studio',
      icon: Sun,
      preview: (
        <div className="h-12 w-full overflow-hidden rounded-lg border border-slate-200 bg-[#f6f8fb] p-1.5">
          <div className="flex h-full gap-1.5">
            <div className="w-4 rounded bg-white border border-slate-200" />
            <div className="flex-1 rounded bg-white border border-slate-200 p-1 space-y-1">
              <div className="h-1.5 w-8 rounded-full bg-indigo-500" />
              <div className="h-1 w-12 rounded-full bg-slate-200" />
            </div>
          </div>
        </div>
      ),
    },
    {
      id: 'dark' as const,
      label: 'Dark',
      desc: 'Deep obsidian workspace for focus',
      icon: Moon,
      preview: (
        <div className="h-12 w-full overflow-hidden rounded-lg border border-slate-700 bg-[#09090b] p-1.5">
          <div className="flex h-full gap-1.5">
            <div className="w-4 rounded bg-[#141720] border border-slate-800" />
            <div className="flex-1 rounded bg-[#141720] border border-slate-800 p-1 space-y-1">
              <div className="h-1.5 w-8 rounded-full bg-indigo-400" />
              <div className="h-1 w-12 rounded-full bg-slate-700" />
            </div>
          </div>
        </div>
      ),
    },
    {
      id: 'auto' as const,
      label: 'System',
      desc: 'Follow your operating system setting',
      icon: Monitor,
      preview: (
        <div className="flex h-12 w-full overflow-hidden rounded-lg border border-slate-500/40">
          <div className="w-1/2 bg-[#f6f8fb] p-1.5">
            <div className="h-full rounded bg-white border border-slate-200" />
          </div>
          <div className="w-1/2 bg-[#09090b] p-1.5">
            <div className="h-full rounded bg-[#141720] border border-slate-800" />
          </div>
        </div>
      ),
    },
  ];

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Settings</h1>
        <p className="text-sm text-slate-400 mt-1">
          Appearance, your account, and the services this app depends on.
        </p>
      </div>

      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle className="text-base">Appearance</CardTitle>
            <p className="mt-0.5 text-xs text-slate-500">
              Switch between crisp Daylight White Mode and Obsidian Dark Mode. Currently showing{' '}
              <span className="font-medium capitalize text-slate-300">{effectiveTheme}</span>.
            </p>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {themeOptions.map((opt) => {
              const active = theme === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setTheme(opt.id)}
                  className={cn(
                    'relative flex flex-col gap-2.5 rounded-xl border p-3 text-left transition-all',
                    active
                      ? 'border-indigo-500 bg-indigo-500/10 ring-1 ring-indigo-500/40'
                      : 'border-slate-800 bg-slate-950/40 hover:border-slate-600',
                  )}
                >
                  {opt.preview}
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-100">
                      <opt.icon className="h-3.5 w-3.5" />
                      {opt.label}
                    </span>
                    {active && <Check className="h-4 w-4 text-indigo-400" />}
                  </div>
                  <p className="text-[11px] leading-snug text-slate-500">{opt.desc}</p>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Account</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">Name</p>
              <p className="text-sm text-slate-200 mt-1">{user?.full_name ?? '—'}</p>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">Email</p>
              <p className="text-sm text-slate-200 mt-1 break-all">{user?.email ?? '—'}</p>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">Role</p>
              <p className="text-sm text-slate-200 mt-1 capitalize">{user?.role ?? '—'}</p>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 uppercase tracking-wide">Chat detail level</p>
              <p className="text-sm text-slate-200 mt-1 capitalize">{user?.expertise_level ?? '—'}</p>
            </div>
          </div>
          <p className="text-xs text-slate-500">
            Profile editing is Planned — the backend has no account update endpoint yet.
          </p>
          <div>
            <Button variant="danger" size="sm" leftIcon={<LogOut className="w-4 h-4" />} onClick={logout}>
              Sign out
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="flex items-center justify-between flex-row">
          <CardTitle className="text-base">Services</CardTitle>
          <Button
            variant="outline"
            size="sm"
            leftIcon={<RefreshCw className="w-4 h-4" />}
            isLoading={health.isFetching}
            onClick={() => health.refetch()}
          >
            Check now
          </Button>
        </CardHeader>
        <CardContent>
          {unreachable ? (
            <>
              <p className="text-sm text-amber-400">
                The API at <code className="font-mono text-xs">{env.API_URL}</code> is not responding.
              </p>
              <code className="block mt-2 text-[11px] font-mono text-slate-400 break-all">
                {'cd backend && .venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000'}
              </code>
            </>
          ) : health.isLoading ? (
            <p className="text-sm text-slate-500">Checking services…</p>
          ) : (
            <div className="divide-y divide-slate-800">
              {SERVICES.map((service) => (
                <ServiceRow key={service.key} service={service} checks={checks} />
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">How DataMentor works</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-sm text-slate-400">
          <p>
            Upload a dataset to profile it, then run a decision analysis to get a quality and fairness read,
            detected problems, a preprocessing plan, and ranked algorithm recommendations with explanations.
          </p>
          <p className="text-slate-300">
            It does not train models and does not report accuracy, F1 or AUC — it stops at recommendations.
          </p>
          <p className="text-xs text-slate-500">Backend version {health.data?.version ?? '—'}</p>
        </CardContent>
      </Card>
    </div>
  );
}
