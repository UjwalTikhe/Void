import { jumpToSection } from '@/lib/useActiveSection';
import { cn } from '@/utils/cn';

export interface Stage {
  id: string;
  label: string;
}

export function StoryRail({ stages, active }: { stages: Stage[]; active: string }) {
  const activeIndex = Math.max(0, stages.findIndex((stage) => stage.id === active));
  const progress = stages.length > 1 ? (activeIndex / (stages.length - 1)) * 100 : 0;

  return (
    <nav aria-label="Analysis stages" className="hidden lg:block">
      <div className="sticky top-0 pt-1">
        <p className="mb-3 text-[11px] uppercase tracking-[0.18em] text-slate-500">The journey</p>
        <ol className="relative border-l border-slate-800">
          <span
            aria-hidden
            className="absolute left-0 top-0 w-px bg-indigo-500 transition-all duration-500 ease-out"
            style={{ height: `${progress}%` }}
          />
          {stages.map((stage, index) => {
            const isActive = stage.id === active;
            const isPast = index < activeIndex;
            return (
              <li key={stage.id} className="relative">
                <button
                  type="button"
                  onClick={() => jumpToSection(stage.id)}
                  className={cn(
                    'flex w-full items-center gap-2.5 py-2 pl-4 pr-2 text-left text-xs transition-colors',
                    isActive ? 'font-medium text-slate-100' : 'text-slate-500 hover:text-slate-300',
                  )}
                >
                  <span
                    aria-hidden
                    className={cn(
                      'absolute -left-[3.5px] top-1/2 h-1.5 w-1.5 -translate-y-1/2 rounded-full transition-colors',
                      isActive ? 'bg-indigo-400' : isPast ? 'bg-slate-600' : 'bg-slate-800',
                    )}
                  />
                  <span className="tabular-nums text-slate-600">{String(index + 1).padStart(2, '0')}</span>
                  <span className="truncate">{stage.label}</span>
                </button>
              </li>
            );
          })}
        </ol>
      </div>
    </nav>
  );
}

export function StageTabs({ stages, active }: { stages: Stage[]; active: string }) {
  return (
    <div className="sticky top-0 z-20 -mx-6 mb-5 border-b border-slate-800 bg-slate-950/95 px-6 py-2 lg:hidden">
      <div className="flex gap-2 overflow-x-auto">
        {stages.map((stage, index) => (
          <button
            key={stage.id}
            type="button"
            onClick={() => jumpToSection(stage.id)}
            className={cn(
              'shrink-0 rounded-full border px-3 py-1 text-xs transition-colors',
              stage.id === active
                ? 'border-indigo-500/40 bg-indigo-500/10 text-slate-100'
                : 'border-slate-800 text-slate-500 hover:text-slate-300',
            )}
          >
            <span className="tabular-nums text-slate-600">{index + 1}</span> {stage.label}
          </button>
        ))}
      </div>
    </div>
  );
}
