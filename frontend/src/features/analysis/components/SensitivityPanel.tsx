import { Chip, Stat } from './story/Scene';
import { Term } from './story/Term';
import type { SensitivityResult } from '../types/analysis.types';

const STABILITY: Record<SensitivityResult['stability'], { tone: 'good' | 'warn' | 'bad'; label: string }> = {
  stable: { tone: 'good', label: 'Holds up' },
  moderate: { tone: 'warn', label: 'Shifts a little' },
  volatile: { tone: 'bad', label: 'Shifts a lot' },
};

const SCENARIO_LABELS: Record<string, string> = {
  interpretability_first: 'If you need to explain every decision',
  accuracy_first: 'If getting it right matters most',
  speed_first: 'If it has to answer instantly',
  robustness_first: 'If the data is messy or shifting',
};

export function SensitivityPanel({ sensitivity }: { sensitivity: SensitivityResult }) {
  const stability = STABILITY[sensitivity.stability];
  const changed = sensitivity.scenarios.filter((scenario) => scenario.top.algorithm_id !== sensitivity.baseline_top_id);

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-[minmax(0,200px)_minmax(0,1fr)]">
        <Stat
          label="Verdict"
          value={<Chip tone={stability.tone}>{stability.label}</Chip>}
          hint={`${changed.length} of ${sensitivity.scenarios.length} priorities changed the top pick`}
        />
        <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
          <p className="text-sm leading-relaxed text-slate-300">{sensitivity.message}</p>
          <p className="mt-2 text-xs text-slate-500">
            Starting point:{' '}
            <span className="text-slate-300">{sensitivity.baseline_top_name}</span>
          </p>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {sensitivity.scenarios.map((scenario) => {
          const isDifferent = scenario.top.algorithm_id !== sensitivity.baseline_top_id;
          return (
            <div
              key={scenario.scenario}
              className={`rounded-xl border p-4 ${isDifferent ? 'border-amber-500/25 bg-amber-500/[0.04]' : 'border-slate-800 bg-slate-950/50'}`}
            >
              <p className="text-xs leading-relaxed text-slate-400">
                {SCENARIO_LABELS[scenario.scenario] ?? scenario.scenario.replace(/_/g, ' ')}
              </p>
              <p className="mt-2 text-sm font-semibold text-slate-100">{scenario.top.name}</p>
              <div className="mt-2 flex items-center gap-2">
                <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                  <div
                    className="h-full rounded-full bg-indigo-500"
                    style={{ width: `${Math.min(100, Math.max(0, scenario.top.match_score))}%` }}
                  />
                </div>
                <span className="w-12 text-right text-xs tabular-nums text-slate-400">{scenario.top.match_score}</span>
              </div>
              {isDifferent && (
                <p className="mt-2 text-[11px] text-amber-200/80">
                  Different from the starting point — this priority is what moved it.
                </p>
              )}
            </div>
          );
        })}
      </div>

      <p className="text-xs leading-relaxed text-slate-500">
        <Term explain="Re-ranking the same algorithms under different priorities to see whether the recommendation depends on the data or only on what you said you care about.">
          Decision sensitivity
        </Term>{' '}
        re-ranks the same options under different priorities. Nothing is trained and no accuracy is measured — it only
        shows how much your stated priority changes the answer.
      </p>
    </div>
  );
}
