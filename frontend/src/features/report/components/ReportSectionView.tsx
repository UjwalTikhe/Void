import type { ReportItem, ReportSection, ReportTone } from '../types/report.types';
import { cn } from '@/utils/cn';

const TONE_BORDER: Record<ReportTone, string> = {
  neutral: 'border-slate-800',
  info: 'border-sky-500/30',
  good: 'border-emerald-500/30',
  warn: 'border-amber-500/30',
  bad: 'border-red-500/30',
};

const TONE_BAR: Record<ReportTone, string> = {
  neutral: 'bg-slate-600',
  info: 'bg-sky-400',
  good: 'bg-emerald-400',
  warn: 'bg-amber-400',
  bad: 'bg-red-400',
};

function Metric({ label, value, hint }: { label: string; value: string; hint?: string | null }) {
  return (
    <div className="bg-slate-950/70 px-4 py-3">
      <p className="text-[11px] uppercase tracking-[0.12em] text-slate-500">{label}</p>
      <p className="mt-1 text-base font-semibold tabular-nums text-slate-100">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

function Item({ item }: { item: ReportItem }) {
  return (
    <li className={cn('relative overflow-hidden rounded-lg border bg-slate-900/30 py-3 pl-4 pr-4', TONE_BORDER[item.tone])}>
      <span aria-hidden className={cn('absolute left-0 top-0 h-full w-px', TONE_BAR[item.tone])} />
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <p className="text-sm font-medium text-slate-100">{item.title}</p>
        {item.meta && <p className="text-xs text-slate-500">{item.meta}</p>}
      </div>
      {item.body && <p className="mt-1.5 text-sm leading-relaxed text-slate-400">{item.body}</p>}
      {item.chips.length > 0 && (
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {item.chips.map((chip) => (
            <span key={chip} className="rounded border border-slate-800 bg-slate-950/60 px-1.5 py-0.5 text-[11px] text-slate-400">
              {chip}
            </span>
          ))}
        </div>
      )}
    </li>
  );
}

export function ReportSectionView({ section, number, isLast }: { section: ReportSection; number: string; isLast: boolean }) {
  return (
    <section id={`report-${section.id}`} className="grid scroll-mt-20 grid-cols-[auto_minmax(0,1fr)] gap-x-4 sm:gap-x-6">
      <div className="flex flex-col items-center gap-3">
        <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-slate-700 bg-slate-950 text-xs tabular-nums text-slate-300">
          {number}
        </span>
        {!isLast && <span aria-hidden className="w-px flex-1 bg-slate-800" />}
      </div>

      <div className="min-w-0 pb-12">
        <h3 className="text-lg font-semibold tracking-tight text-slate-100">{section.title}</h3>
        {section.lead && <p className="mt-2 max-w-3xl text-base leading-relaxed text-slate-300">{section.lead}</p>}

        {section.paragraphs.length > 0 && (
          <div className="mt-4 space-y-2.5">
            {section.paragraphs.map((paragraph) => (
              <p key={paragraph} className="max-w-3xl text-sm leading-relaxed text-slate-400">
                {paragraph}
              </p>
            ))}
          </div>
        )}

        {section.metrics.length > 0 && (
          <div className="mt-5 grid gap-px overflow-hidden rounded-xl border border-slate-800 bg-slate-800 sm:grid-cols-2 lg:grid-cols-3">
            {section.metrics.map((metric) => (
              <Metric key={metric.label} {...metric} />
            ))}
          </div>
        )}

        {section.table && (
          <div className="mt-5 overflow-hidden rounded-xl border border-slate-800">
            <div className="max-h-[26rem] overflow-auto">
              <table className="w-full border-collapse text-left text-sm">
                <thead className="sticky top-0 bg-slate-900">
                  <tr>
                    {section.table.columns.map((column) => (
                      <th key={column} className="border-b border-slate-800 px-3 py-2 text-[11px] font-medium uppercase tracking-[0.1em] text-slate-500">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {section.table.rows.map((row, index) => (
                    <tr key={index} className="odd:bg-slate-950/40">
                      {row.map((cell, cellIndex) => (
                        <td
                          key={cellIndex}
                          className={cn(
                            'border-b border-slate-800/70 px-3 py-2 align-top text-slate-400',
                            cellIndex === 0 && 'text-slate-200',
                            cellIndex > 0 && 'tabular-nums',
                          )}
                        >
                          {cell}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {section.items.length > 0 && (
          <ul className="mt-5 space-y-2.5">
            {section.items.map((item, index) => (
              <Item key={`${item.title}-${index}`} item={item} />
            ))}
          </ul>
        )}

        {section.note && (
          <p className="mt-5 max-w-3xl rounded-lg border border-slate-800 bg-slate-950/60 px-3.5 py-2.5 text-xs leading-relaxed text-slate-500">
            {section.note}
          </p>
        )}
      </div>
    </section>
  );
}
