import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import { Chip } from './story/Scene';
import { Term } from './story/Term';
import type { Recommendation } from '../types/analysis.types';

export function RecommendationsPanel({ recommendations }: { recommendations: Recommendation[] }) {
  if (recommendations.length === 0) {
    return (
      <p className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-sm text-slate-400">
        No algorithm was a clear fit for this dataset and goal. Fixing the items in the earlier stages usually changes
        that — run the analysis again afterwards.
      </p>
    );
  }

  return (
    <ol className="space-y-4">
      {recommendations.map((recommendation, index) => (
        <li
          key={recommendation.algorithm_id}
          className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 first:border-indigo-500/30 first:bg-indigo-500/[0.04]"
        >
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border border-slate-700 bg-slate-900 text-xs font-bold tabular-nums text-slate-200">
                {index + 1}
              </span>
              <div>
                <h4 className="text-base font-semibold text-slate-100">{recommendation.name}</h4>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <Chip tone="info">
                    <Term explain="The family this algorithm belongs to, which tells you how it learns and how easy it is to explain.">
                      {recommendation.category.replace(/_/g, ' ')}
                    </Term>
                  </Chip>
                  {index === 0 && <Chip tone="good">Best fit for your goal</Chip>}
                </div>
              </div>
            </div>

            <div className="w-full min-w-[160px] sm:w-44">
              <div className="flex items-baseline justify-between text-xs">
                <span className="text-slate-500">
                  <Term explain="How well this algorithm matches your data shape and goal — a ranking aid, not a prediction of accuracy. Nothing was trained.">
                    Fit
                  </Term>
                </span>
                <span className="font-semibold tabular-nums text-slate-200">{recommendation.match_score}/100</span>
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-800">
                <div
                  className="h-full rounded-full bg-indigo-500"
                  style={{ width: `${Math.min(100, Math.max(0, recommendation.match_score))}%` }}
                />
              </div>
            </div>
          </div>

          {recommendation.reasons.length > 0 && (
            <div className="mt-4">
              <p className="mb-2 text-[11px] uppercase tracking-[0.14em] text-slate-500">Why it fits</p>
              <ul className="space-y-1.5">
                {recommendation.reasons.map((reason) => (
                  <li key={reason} className="flex gap-2 text-sm leading-relaxed text-slate-300">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {recommendation.caveats.length > 0 && (
            <div className="mt-4">
              <p className="mb-2 text-[11px] uppercase tracking-[0.14em] text-slate-500">Watch out for</p>
              <ul className="space-y-1.5">
                {recommendation.caveats.map((caveat) => (
                  <li key={caveat} className="flex gap-2 text-sm leading-relaxed text-slate-400">
                    <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                    <span>{caveat}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {recommendation.required_preprocessing.length > 0 && (
            <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-slate-800 pt-3">
              <span className="text-[11px] uppercase tracking-[0.14em] text-slate-500">Needs first</span>
              {recommendation.required_preprocessing.map((item) => (
                <Chip key={item}>{item.replace(/_/g, ' ')}</Chip>
              ))}
            </div>
          )}
        </li>
      ))}
    </ol>
  );
}
