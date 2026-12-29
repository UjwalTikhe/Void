import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { RefreshCw } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { datasetApi } from '@/features/datasets/api/datasetApi';
import { Chip } from './story/Scene';
import { Term } from './story/Term';
import type { AnalysisResult } from '../types/analysis.types';

export function TargetConfirmation({
  result,
  datasetId,
  onRerun,
  isRerunning,
}: {
  result: AnalysisResult;
  datasetId: string;
  onRerun: (targetColumn: string) => void;
  isRerunning: boolean;
}) {
  const [override, setOverride] = useState<string>('');

  const { data: profile } = useQuery({
    queryKey: ['datasets', 'profile', datasetId],
    queryFn: () => datasetApi.getDatasetProfile(datasetId),
    enabled: !!datasetId,
    retry: false,
  });

  const suggested = result.suggested_target;
  const effective = result.target_column;
  const wasOverridden = !!suggested && !!effective && suggested !== effective;
  const selected = override || effective || suggested || '';
  const alternatives = (profile?.columns ?? []).map((column) => column.name).filter((name) => name !== selected);

  return (
    <div className="space-y-5">
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,260px)]">
        <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
          <p className="text-[11px] uppercase tracking-[0.14em] text-slate-500">
            <Term explain="The column the system believes you are trying to predict. Everything downstream — the problem type, the preparation steps, the algorithm ranking — follows from this one choice.">
              The thing you are predicting
            </Term>
          </p>
          <p className="mt-1 break-words text-2xl font-bold text-slate-100">{effective || 'Nothing detected'}</p>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {result.problem_type && <Chip tone="info">{result.problem_type.replace(/_/g, ' ')}</Chip>}
            {wasOverridden && <Chip tone="warn">You changed this from {suggested}</Chip>}
          </div>
          {!effective && (
            <p className="mt-3 text-sm leading-relaxed text-slate-400">
              No column looked like an answer to predict. Pick one below and re-run — that is enough to get a full
              analysis.
            </p>
          )}
        </div>

        {result.target_candidates.length > 0 && (
          <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
            <p className="text-[11px] uppercase tracking-[0.14em] text-slate-500">
              <Term explain="Every column was scored on how much it looks like the answer you want to predict: its type, how many distinct values it has, and whether other columns give it away.">
                How it decided
              </Term>
            </p>
            <ul className="mt-3 space-y-2">
              {result.target_candidates.slice(0, 4).map((candidate) => (
                <li key={candidate.column}>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="w-24 truncate text-slate-300" title={candidate.column}>{candidate.column}</span>
                    <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                      <span
                        className="block h-full rounded-full bg-indigo-500"
                        style={{ width: `${Math.min(100, Math.max(0, candidate.score))}%` }}
                      />
                    </span>
                    <span className="w-7 text-right tabular-nums text-slate-400">{Math.round(candidate.score)}</span>
                  </div>
                  {candidate.reasons.length > 0 && (
                    <p className="mt-1 pl-0 text-[11px] leading-relaxed text-slate-500">{candidate.reasons[0]}</p>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/40 p-4 sm:flex-row sm:items-end">
        <div className="flex-1">
          <label htmlFor="target-override" className="mb-1.5 block text-xs font-medium text-slate-400">
            Wrong column? Pick the right one and re-run — nothing else changes.
          </label>
          <select
            id="target-override"
            value={override}
            onChange={(event) => setOverride(event.target.value)}
            className="h-10 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 text-sm text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            <option value="">Currently: {selected || 'none'}</option>
            {alternatives.map((name) => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
        </div>
        <Button
          variant="secondary"
          disabled={!override || override === selected}
          isLoading={isRerunning}
          leftIcon={<RefreshCw className="h-4 w-4" />}
          onClick={() => override && onRerun(override)}
        >
          Re-run with this column
        </Button>
      </div>
    </div>
  );
}
