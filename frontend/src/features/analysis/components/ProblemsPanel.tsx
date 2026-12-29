import { Chip } from './story/Scene';
import { Term } from './story/Term';
import type { ProblemStatement, Severity } from '../types/analysis.types';

const SEVERITY_TONE: Record<Severity, 'bad' | 'warn' | 'info'> = {
  critical: 'bad',
  warning: 'warn',
  info: 'info',
};

const SEVERITY_LABEL: Record<Severity, string> = {
  critical: 'Must fix first',
  warning: 'Worth fixing',
  info: 'Good to know',
};

export function ProblemsPanel({ problems }: { problems: ProblemStatement[] }) {
  if (problems.length === 0) {
    return (
      <p className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] p-4 text-sm text-emerald-100/80">
        Nothing here blocks the analysis. The checks that usually stop a project — no usable target, mostly-empty
        columns, contradictory types — all passed.
      </p>
    );
  }

  return (
    <ol className="space-y-3">
      {problems.map((problem, index) => (
        <li key={`${problem.problem_type}-${index}`} className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-sm font-semibold text-slate-100">{problem.title}</p>
              <p className="mt-1 text-sm leading-relaxed text-slate-400">{problem.description}</p>
            </div>
            <Chip tone={SEVERITY_TONE[problem.severity]}>{SEVERITY_LABEL[problem.severity]}</Chip>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs">
            <span className="text-slate-500">
              Affects{' '}
              <Term explain="What this problem damages if you ignore it — the data itself, the model choice, or the decision you end up making.">
                <span className="text-slate-300">{problem.affects.replace(/_/g, ' ')}</span>
              </Term>
            </span>
            {problem.evidence_columns.length > 0 && (
              <span className="flex flex-wrap items-center gap-1.5">
                <span className="text-slate-500">Seen in</span>
                {problem.evidence_columns.map((col) => (
                  <Chip key={col}>{col}</Chip>
                ))}
              </span>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}
