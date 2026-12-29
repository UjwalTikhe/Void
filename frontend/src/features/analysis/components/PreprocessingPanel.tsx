import { useState } from 'react';
import { ArrowRight, Eye, EyeOff } from 'lucide-react';
import { Chip, Stat } from './story/Scene';
import { Term } from './story/Term';
import type { PreprocessingPlan, PreviewResult } from '../types/analysis.types';

const MAX_SAMPLE_COLS = 6;

export function PreprocessingPanel({ plan, preview }: { plan: PreprocessingPlan; preview?: PreviewResult | null }) {
  const [showPreview, setShowPreview] = useState(false);

  if (plan.steps.length === 0) {
    return (
      <p className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-sm text-slate-400">
        No preparation steps were needed for this dataset.
      </p>
    );
  }

  return (
    <div className="space-y-5">
      {preview && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={() => setShowPreview(!showPreview)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-slate-600 hover:text-slate-100"
          >
            {showPreview ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
            {showPreview ? 'Hide the sample rows' : 'Show what changes on real rows'}
          </button>
        </div>
      )}

      {showPreview && preview ? (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <Stat label="Rows" value={`${preview.rows_before.toLocaleString()} → ${preview.rows_after.toLocaleString()}`} />
            <Stat label="Columns" value={`${preview.columns_before} → ${preview.columns_after}`} />
            <Stat label="Steps applied" value={preview.steps_applied.length} />
          </div>

          {(preview.dropped_columns.length > 0 || preview.added_columns.length > 0) && (
            <div className="space-y-2">
              {preview.dropped_columns.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs text-slate-500">Removed:</span>
                  {preview.dropped_columns.map((col) => (
                    <span key={col} className="rounded-md border border-red-500/25 bg-red-500/10 px-2 py-0.5 text-[11px] text-red-200 line-through">
                      {col}
                    </span>
                  ))}
                </div>
              )}
              {preview.added_columns.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs text-slate-500">Created:</span>
                  {preview.added_columns.map((col) => (
                    <Chip key={col} tone="good">{col}</Chip>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
            <SampleTable title="Before" rows={preview.sample_before} accent="text-slate-400" />
            <div className="hidden items-center justify-center pt-10 text-slate-600 lg:flex">
              <ArrowRight className="h-5 w-5" />
            </div>
            <SampleTable title="After" rows={preview.sample_after} accent="text-indigo-300" />
          </div>

          <p className="text-xs leading-relaxed text-slate-500">
            This preview runs on a small sample only. Your uploaded file is never modified — the steps below are
            instructions you can hand to any tool.
          </p>
        </div>
      ) : (
        <ol className="relative space-y-3 border-l border-slate-800 pl-6">
          {plan.steps.map((step) => (
            <li key={step.order} className="relative">
              <span
                aria-hidden
                className="absolute -left-[31px] top-1 flex h-5 w-5 items-center justify-center rounded-full border border-slate-700 bg-slate-950 text-[10px] font-bold tabular-nums text-slate-300"
              >
                {step.order}
              </span>
              <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-medium text-slate-100">{step.title}</p>
                  <Chip tone="info">
                    <Term explain="The technical name for this operation, the one you would search for in a library or a BI tool.">
                      {step.action.replace(/_/g, ' ')}
                    </Term>
                  </Chip>
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{step.rationale}</p>
                {step.addresses && (
                  <p className="mt-2 text-xs text-slate-500">
                    Fixes: <span className="text-slate-400">{step.addresses.replace(/_/g, ' ')}</span>
                  </p>
                )}
                {step.columns.length > 0 && (
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {step.columns.slice(0, 12).map((col) => (
                      <Chip key={col}>{col}</Chip>
                    ))}
                    {step.columns.length > 12 && (
                      <span className="self-center text-[11px] text-slate-500">+{step.columns.length - 12} more</span>
                    )}
                  </div>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}

function SampleTable({ title, rows, accent }: { title: string; rows: Record<string, unknown>[]; accent: string }) {
  const columns = Object.keys(rows[0] ?? {}).slice(0, MAX_SAMPLE_COLS);
  return (
    <div className="overflow-hidden rounded-xl border border-slate-800">
      <div className="border-b border-slate-800 bg-slate-950 px-3 py-2">
        <span className={`text-xs font-semibold uppercase tracking-[0.14em] ${accent}`}>{title}</span>
      </div>
      {columns.length === 0 ? (
        <p className="p-3 text-xs text-slate-500">No sample rows available.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-800">
                {columns.map((col) => (
                  <th key={col} className="px-3 py-2 text-left font-medium whitespace-nowrap text-slate-400">{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, 5).map((row, index) => (
                <tr key={index} className="border-b border-slate-800/60 last:border-0">
                  {columns.map((col) => (
                    <td key={col} className="max-w-[140px] truncate px-3 py-2 whitespace-nowrap text-slate-300">
                      {row[col] === null || row[col] === undefined ? (
                        <span className="text-slate-600">empty</span>
                      ) : (
                        String(row[col])
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
