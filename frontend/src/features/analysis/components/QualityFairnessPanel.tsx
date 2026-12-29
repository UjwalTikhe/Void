import { AlertTriangle, Info, ShieldAlert, XCircle } from 'lucide-react';
import { Chip } from './story/Scene';
import { Term } from './story/Term';
import type { QualityReport, Severity } from '../types/analysis.types';

const SEVERITY_ICON = {
  critical: <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-400" />,
  warning: <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />,
  info: <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />,
};

const SEVERITY_ORDER: Severity[] = ['critical', 'warning', 'info'];

const SEVERITY_LABEL: Record<Severity, string> = {
  critical: 'Must fix first',
  warning: 'Worth fixing',
  info: 'Good to know',
};

function scoreBand(score: number) {
  if (score >= 80) return { bar: 'bg-emerald-500', text: 'text-emerald-300', tone: 'good' as const };
  if (score >= 55) return { bar: 'bg-amber-500', text: 'text-amber-300', tone: 'warn' as const };
  return { bar: 'bg-red-500', text: 'text-red-300', tone: 'bad' as const };
}

export function QualityFairnessPanel({ quality }: { quality: QualityReport }) {
  const band = scoreBand(quality.overall_score);
  const grouped = SEVERITY_ORDER.map((severity) => ({
    severity,
    issues: quality.issues.filter((issue) => issue.severity === severity),
  })).filter((group) => group.issues.length > 0);

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-[minmax(0,220px)_minmax(0,1fr)]">
        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
          <p className="text-[11px] uppercase tracking-[0.14em] text-slate-500">
            <Term explain="A single 0-100 summary of how trustworthy this data looks: missing values, duplicates, type conflicts, and balance all feed into it.">
              Data health
            </Term>
          </p>
          <p className={`mt-1 text-3xl font-bold tabular-nums ${band.text}`}>
            {quality.overall_score}
            <span className="text-base font-medium text-slate-500">/100</span>
          </p>
          <div className="mt-3 h-1.5 overflow-hidden rounded-full bg-slate-800">
            <div
              className={`h-full rounded-full ${band.bar}`}
              style={{ width: `${Math.min(100, Math.max(0, quality.overall_score))}%` }}
            />
          </div>
          <dl className="mt-4 space-y-1.5 text-xs">
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Rows</dt>
              <dd className="tabular-nums text-slate-200">{quality.row_count.toLocaleString()}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Columns</dt>
              <dd className="tabular-nums text-slate-200">{quality.column_count}</dd>
            </div>
            <div className="flex justify-between gap-3">
              <dt className="text-slate-500">Findings</dt>
              <dd className="tabular-nums text-slate-200">{quality.issues.length}</dd>
            </div>
          </dl>
        </div>

        <div className="space-y-4">
          {quality.sensitive_attributes.length > 0 && (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/[0.06] p-4">
              <h4 className="flex items-center gap-2 text-sm font-semibold text-amber-100">
                <ShieldAlert className="h-4 w-4 text-amber-400" />
                Columns that describe people
              </h4>
              <p className="mt-1 text-xs leading-relaxed text-amber-100/70">
                These can carry bias. Keep them only if the decision genuinely needs them, and check the fairness
                findings below before you use any of them.
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {quality.sensitive_attributes.map((attr) => (
                  <Chip key={attr} tone="warn">{attr}</Chip>
                ))}
              </div>
            </div>
          )}

          {quality.fairness.length > 0 && (
            <div>
              <h4 className="mb-2 text-sm font-semibold text-slate-200">
                <Term explain="A check for whether the data represents groups of people unevenly, or whether outcomes and missing values fall harder on one group.">
                  Fairness
                </Term>{' '}
                findings
              </h4>
              <ul className="space-y-2">
                {quality.fairness.map((finding, index) => (
                  <li key={`${finding.attribute}-${finding.finding_type}-${index}`} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Chip tone="info">{finding.attribute}</Chip>
                      <span className="text-[11px] text-slate-500">{finding.finding_type.replace(/_/g, ' ')}</span>
                      {finding.metric != null && (
                        <span className="text-[11px] tabular-nums text-slate-400">{finding.metric}</span>
                      )}
                    </div>
                    <p className="mt-2 text-sm leading-relaxed text-slate-300">{finding.message}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {quality.sensitive_attributes.length === 0 && quality.fairness.length === 0 && (
            <p className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-sm text-slate-400">
              No columns describing people were flagged, and no fairness concerns came up.
            </p>
          )}
        </div>
      </div>

      {grouped.length === 0 ? (
        <p className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.06] p-4 text-sm text-emerald-100/80">
          Nothing was flagged. Missing values, duplicates, and column types all look consistent.
        </p>
      ) : (
        <div className="space-y-5">
          {grouped.map(({ severity, issues }) => (
            <div key={severity}>
              <div className="mb-2 flex items-baseline gap-2">
                <h4 className="text-sm font-semibold text-slate-200">{SEVERITY_LABEL[severity]}</h4>
                <span className="text-xs tabular-nums text-slate-500">{issues.length}</span>
              </div>
              <ul className="space-y-2">
                {issues.map((issue, index) => (
                  <li
                    key={`${issue.check}-${index}`}
                    className="flex items-start gap-3 rounded-lg border border-slate-800 bg-slate-950/50 p-3"
                  >
                    {SEVERITY_ICON[issue.severity]}
                    <div className="min-w-0">
                      <p className="text-sm font-medium text-slate-200">{issue.title}</p>
                      <p className="mt-0.5 text-sm leading-relaxed text-slate-400">{issue.message}</p>
                      {issue.columns.length > 0 && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {issue.columns.map((col) => (
                            <Chip key={col}>{col}</Chip>
                          ))}
                        </div>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
