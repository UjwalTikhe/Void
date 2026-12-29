import { useEffect, useId, useMemo, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ChevronDown, Loader2, X } from 'lucide-react';
import { toast } from 'sonner';
import { getApiErrorMessage } from '@/lib/apiError';
import { useTheme } from '@/context/ThemeContext';
import { chartApi } from '../api/chartApi';
import { CHART_KIND_LABELS, type ChartKind, type ChartResult } from '../types/chart.types';

const DARK_SERIES_COLORS = ['#818cf8', '#38bdf8', '#34d399', '#fbbf24', '#f472b6', '#94a3b8'];
const LIGHT_SERIES_COLORS = ['#4f46e5', '#0284c7', '#059669', '#d97706', '#db2777', '#64748b'];

function formatTick(value: number | string): string {
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  const abs = Math.abs(n);
  if (abs >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1).replace(/\.0$/, '')}B`;
  if (abs >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (abs >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, '')}K`;
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

type Row = Record<string, string | number | null>;
interface ScatterDatum {
  pid: string;
  x: number;
  y: number;
}
interface PieDatum {
  pid: string;
  name: string;
  value: number;
}
interface DotProps {
  cx?: number;
  cy?: number;
  index?: number;
}

interface ChartCardProps {
  chart: ChartResult;
  /** A newer chart in this conversation replaced this one, so it is read only. */
  superseded?: boolean;
  /** A chat turn is in flight, so marking has to wait. */
  busy?: boolean;
  onMark?: (chartId: string, pointIds: string[]) => void;
}

export function ChartCard({ chart, superseded = false, busy = false, onMark }: ChartCardProps) {
  const { effectiveTheme } = useTheme();
  const isLight = effectiveTheme === 'light';
  const uid = useId().replace(/:/g, '');
  const palette = useMemo(
    () =>
      isLight
        ? {
            series: LIGHT_SERIES_COLORS,
            grid: '#e2e8f0',
            axis: '#64748b',
            surface: '#ffffff',
            markedFill: 'rgba(245, 158, 11, 0.22)',
            markedStroke: '#d97706',
            cursorFill: 'rgba(79, 70, 229, 0.06)',
            tooltip: {
              backgroundColor: 'rgba(255, 255, 255, 0.96)',
              border: '1px solid #e2e8f0',
              borderRadius: '10px',
              boxShadow: '0 8px 24px -8px rgba(15, 23, 42, 0.16)',
              fontSize: 11,
              color: '#0f172a',
              padding: '6px 10px',
            },
            tooltipLabel: { color: '#475569', fontWeight: 600, marginBottom: 2 },
            tooltipItem: { color: '#0f172a', fontWeight: 500 },
          }
        : {
            series: DARK_SERIES_COLORS,
            grid: '#1e293b',
            axis: '#94a3b8',
            surface: '#0f172a',
            markedFill: 'rgba(245, 158, 11, 0.2)',
            markedStroke: '#fbbf24',
            cursorFill: 'rgba(99, 102, 241, 0.12)',
            tooltip: {
              backgroundColor: 'rgba(15, 23, 42, 0.96)',
              border: '1px solid #334155',
              borderRadius: '10px',
              boxShadow: '0 10px 26px -8px rgba(0, 0, 0, 0.5)',
              fontSize: 11,
              color: '#f1f5f9',
              padding: '6px 10px',
            },
            tooltipLabel: { color: '#94a3b8', fontWeight: 600, marginBottom: 2 },
            tooltipItem: { color: '#f8fafc', fontWeight: 500 },
          },
    [isLight],
  );
  const colourAt = (index: number): string => palette.series[index % palette.series.length] ?? palette.series[0]!;

  const [view, setView] = useState<ChartResult>(chart);
  const [marked, setMarked] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState(false);
  const [showDax, setShowDax] = useState(false);

  useEffect(() => {
    setView(chart);
    setMarked(new Set());
    setShowDax(false);
  }, [chart]);

  const prepared = useMemo(() => prepare(view), [view]);
  const locked = superseded || editing || busy;

  const isRowMarked = (rowIndex: number) => {
    const ids = prepared.rowIds[rowIndex];
    return !!ids?.length && ids.every((id) => marked.has(id));
  };

  const toggleIds = (ids: string[]) => {
    if (locked || !ids.length) return;
    setMarked((previous) => {
      const next = new Set(previous);
      const remove = ids.every((id) => next.has(id));
      for (const id of ids) {
        if (remove) next.delete(id);
        else next.add(id);
      }
      return next;
    });
  };

  // One click marks the whole category, which is what "hide 2024" means to a reader.
  const handleCategoryClick = (state: { activeTooltipIndex?: number } | null) => {
    const index = state?.activeTooltipIndex;
    if (index === undefined || index === null) return;
    const ids = prepared.rowIds[index];
    if (ids) toggleIds(ids);
  };

  const removeFilter = async (index: number) => {
    setEditing(true);
    try {
      setView(await chartApi.removeFilter(view.chart_id, index));
      setMarked(new Set());
    } catch (error) {
      toast.error(getApiErrorMessage(error, 'That filter could not be removed.'));
    } finally {
      setEditing(false);
    }
  };

  const changeKind = async (kind: ChartKind) => {
    if (kind === view.spec.kind || locked) return;
    setEditing(true);
    try {
      setView(await chartApi.setKind(view.chart_id, kind));
      setMarked(new Set());
    } catch (error) {
      toast.error(getApiErrorMessage(error, 'The chart type could not be changed.'));
    } finally {
      setEditing(false);
    }
  };

  const renderDot = (color: string) => (props: DotProps) => {
    const { cx, cy, index } = props;
    if (cx === undefined || cy === undefined || index === undefined) return <g />;
    const on = isRowMarked(index);
    return (
      <circle
        key={`dot-${index}`}
        cx={cx}
        cy={cy}
        r={on ? 5 : 3}
        fill={on ? palette.markedStroke : color}
        stroke={palette.surface}
        strokeWidth={1.5}
      />
    );
  };

  const renderScatterPoint = (color: string) => (props: { cx?: number; cy?: number; payload?: ScatterDatum }) => {
    const { cx, cy, payload } = props;
    if (!payload || cx === undefined || cy === undefined) return <g />;
    const on = marked.has(payload.pid);
    return (
      <circle
        cx={cx}
        cy={cy}
        r={on ? 6 : 4.2}
        fill={on ? palette.markedFill : color}
        stroke={on ? palette.markedStroke : palette.surface}
        strokeWidth={on ? 2 : 1.2}
        style={{ cursor: locked ? 'default' : 'pointer' }}
        onClick={() => toggleIds([payload.pid])}
      />
    );
  };

  const plot = () => {
    const kind = view.spec.kind;
    const common = {
      margin: { top: 14, right: 12, bottom: 4, left: -14 },
      onClick: handleCategoryClick as (state: any) => void,
      style: { cursor: locked ? 'default' : 'pointer' },
    };

    if (kind === 'table') {
      return (
        <div className="h-52 overflow-auto rounded-md border border-slate-800">
          <table className="w-full text-[11px]">
            <thead className="sticky top-0 bg-slate-900 text-slate-400">
              <tr>
                <th className="px-2 py-1.5 text-left font-medium">{view.spec.x.name}</th>
                {view.series_names.length > 0 && (
                  <th className="px-2 py-1.5 text-left font-medium">{view.spec.series?.name}</th>
                )}
                <th className="px-2 py-1.5 text-right font-medium">{prepared.measureName}</th>
              </tr>
            </thead>
            <tbody>
              {view.points.map((point) => {
                const on = marked.has(point.id);
                return (
                  <tr
                    key={point.id}
                    onClick={() => toggleIds([point.id])}
                    className={`border-t border-slate-800/70 ${on ? 'bg-slate-800 text-slate-500 line-through' : 'text-slate-300'}`}
                    style={{ cursor: locked ? 'default' : 'pointer' }}
                  >
                    <td className="px-2 py-1">{String(point.x)}</td>
                    {view.series_names.length > 0 && <td className="px-2 py-1">{point.series ?? ''}</td>}
                    <td className="px-2 py-1 text-right tabular-nums">{point.y ?? ''}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      );
    }

    if (kind === 'pie') {
      return (
        <ResponsiveContainer width="100%" height={216}>
          <PieChart>
            <Tooltip contentStyle={palette.tooltip} labelStyle={palette.tooltipLabel} itemStyle={palette.tooltipItem} />
            <Legend wrapperStyle={{ fontSize: 10, color: palette.axis }} iconType="circle" iconSize={8} />
            <Pie
              data={prepared.pie}
              dataKey="value"
              nameKey="name"
              innerRadius={38}
              outerRadius={66}
              paddingAngle={2}
              cornerRadius={4}
              isAnimationActive={false}
              onClick={((slice: { payload?: PieDatum }) => {
                const pid = slice?.payload?.pid;
                if (pid) toggleIds([pid]);
              }) as never}
              style={{ cursor: locked ? 'default' : 'pointer' }}
            >
              {prepared.pie.map((slice, index) => {
                const on = marked.has(slice.pid);
                return (
                  <Cell
                    key={slice.pid}
                    fill={on ? palette.markedFill : colourAt(index)}
                    stroke={on ? palette.markedStroke : palette.surface}
                    strokeWidth={on ? 2 : 1.5}
                  />
                );
              })}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      );
    }

    if (kind === 'scatter') {
      const xIsNumber = view.spec.x.semantic_type === 'numerical';
      return (
        <ResponsiveContainer width="100%" height={216}>
          <ScatterChart margin={common.margin}>
            <CartesianGrid strokeDasharray="4 4" stroke={palette.grid} />
            <XAxis
              dataKey="x"
              type="number"
              name={view.spec.x.name}
              domain={xIsNumber ? ['auto', 'auto'] : undefined}
              tick={{ fill: palette.axis, fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={formatTick}
            />
            <YAxis
              dataKey="y"
              type="number"
              name={prepared.measureName}
              tick={{ fill: palette.axis, fontSize: 10 }}
              axisLine={false}
              tickLine={false}
              tickFormatter={formatTick}
              width={46}
            />
            <Tooltip
              contentStyle={palette.tooltip}
              labelStyle={palette.tooltipLabel}
              itemStyle={palette.tooltipItem}
              cursor={{ strokeDasharray: '4 4', stroke: palette.axis }}
            />
            {prepared.scatter.map((group, index) => (
              <Scatter
                key={group.name || 'single'}
                name={group.name || prepared.measureName}
                data={group.points}
                fill={colourAt(index)}
                isAnimationActive={false}
                shape={renderScatterPoint(colourAt(index)) as never}
              />
            ))}
            {prepared.scatter.length > 1 && <Legend wrapperStyle={{ fontSize: 10, color: palette.axis }} iconType="circle" iconSize={8} />}
          </ScatterChart>
        </ResponsiveContainer>
      );
    }

    const axes = (
      <>
        <CartesianGrid strokeDasharray="4 4" vertical={false} stroke={palette.grid} />
        <XAxis
          dataKey="x"
          tick={{ fill: palette.axis, fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          interval="preserveStartEnd"
          minTickGap={12}
        />
        <YAxis
          tick={{ fill: palette.axis, fontSize: 10 }}
          axisLine={false}
          tickLine={false}
          tickFormatter={formatTick}
          width={46}
        />
        <Tooltip
          contentStyle={palette.tooltip}
          labelStyle={palette.tooltipLabel}
          itemStyle={palette.tooltipItem}
          cursor={{ fill: palette.cursorFill, radius: 6 }}
        />
        {prepared.names.length > 1 && <Legend wrapperStyle={{ fontSize: 10, color: palette.axis }} iconType="circle" iconSize={8} />}
      </>
    );

    const seriesMarks = (isArea: boolean) =>
      prepared.dataKeys.map((key, index) => {
        const color = colourAt(index);
        const name = prepared.names[index] ?? prepared.measureName;
        const gradId = `cc-area-${uid}-${index}`;
        const shared = {
          key,
          type: 'monotone' as const,
          dataKey: key,
          name,
          stroke: color,
          strokeWidth: 2.2,
          isAnimationActive: false,
          dot: renderDot(color) as never,
          activeDot: { r: 5, stroke: palette.surface, strokeWidth: 2 },
        };
        return isArea ? (
          <Area {...shared} fill={`url(#${gradId})`} fillOpacity={1} />
        ) : (
          <Line {...shared} />
        );
      });

    if (kind === 'area') {
      return (
        <ResponsiveContainer width="100%" height={216}>
          <AreaChart data={prepared.rows} {...common}>
            <defs>
              {prepared.dataKeys.map((_, index) => (
                <linearGradient key={index} id={`cc-area-${uid}-${index}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={colourAt(index)} stopOpacity={isLight ? 0.25 : 0.32} />
                  <stop offset="100%" stopColor={colourAt(index)} stopOpacity={0.02} />
                </linearGradient>
              ))}
            </defs>
            {axes}
            {seriesMarks(true)}
          </AreaChart>
        </ResponsiveContainer>
      );
    }

    if (kind === 'line') {
      return (
        <ResponsiveContainer width="100%" height={216}>
          <LineChart data={prepared.rows} {...common}>
            {axes}
            {seriesMarks(false)}
          </LineChart>
        </ResponsiveContainer>
      );
    }

    return (
      <ResponsiveContainer width="100%" height={216}>
        <BarChart data={prepared.rows} {...common}>
          <defs>
            {prepared.dataKeys.map((_, index) => (
              <linearGradient key={index} id={`cc-bar-${uid}-${index}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={colourAt(index)} stopOpacity={1} />
                <stop offset="100%" stopColor={colourAt(index)} stopOpacity={isLight ? 0.72 : 0.62} />
              </linearGradient>
            ))}
          </defs>
          {axes}
          {prepared.dataKeys.map((key, index) => (
            <Bar
              key={key}
              dataKey={key}
              name={prepared.names[index] ?? prepared.measureName}
              fill={`url(#cc-bar-${uid}-${index})`}
              radius={[6, 6, 0, 0]}
              isAnimationActive={false}
              maxBarSize={42}
            >
              {prepared.rows.map((_, rowIndex) => {
                const on = isRowMarked(rowIndex);
                return (
                  <Cell
                    key={rowIndex}
                    fill={on ? palette.markedFill : `url(#cc-bar-${uid}-${index})`}
                    stroke={on ? palette.markedStroke : undefined}
                    strokeWidth={on ? 1.6 : 0}
                  />
                );
              })}
            </Bar>
          ))}
        </BarChart>
      </ResponsiveContainer>
    );
  };

  return (
    <div
      className={`w-full rounded-xl border border-slate-800 bg-slate-900/60 ${
        superseded ? 'opacity-60' : ''
      }`}
    >
      <div className="flex items-start justify-between gap-2 border-b border-slate-800 px-3 py-2">
        <div className="min-w-0">
          <p className="truncate text-xs font-medium text-slate-200">{view.spec.title}</p>
          <p className="truncate text-[10px] text-slate-500">
            {view.understanding || `${view.row_count} rows from ${view.source_name}`}
          </p>
        </div>
        {editing && <Loader2 className="mt-0.5 h-3 w-3 flex-shrink-0 animate-spin text-slate-500" />}
      </div>

      {!superseded && (
        <div className="flex flex-wrap gap-1 border-b border-slate-800 px-3 py-1.5">
          {(Object.keys(CHART_KIND_LABELS) as ChartKind[]).map((kind) => (
            <button
              key={kind}
              type="button"
              onClick={() => changeKind(kind)}
              disabled={locked}
              className={`rounded px-1.5 py-0.5 text-[10px] font-medium transition-colors disabled:cursor-default ${
                view.spec.kind === kind
                  ? 'bg-indigo-600 text-white'
                  : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
              }`}
            >
              {CHART_KIND_LABELS[kind]}
            </button>
          ))}
        </div>
      )}

      <div className="px-2 pt-2">{plot()}</div>

      {view.warning && (
        <p className="px-3 pt-1 text-[10px] text-amber-400">{view.warning}</p>
      )}

      {view.spec.filters.length > 0 && (
        <div className="flex flex-wrap gap-1 px-3 pt-2">
          {view.spec.filters.map((filter, index) => (
            <span
              key={`${filter.field.name}-${filter.op}-${index}`}
              className="flex items-center gap-1 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-[10px] text-slate-300"
            >
              {filter.label}
              <button
                type="button"
                onClick={() => removeFilter(index)}
                disabled={locked}
                aria-label={`Remove ${filter.label}`}
                className="text-slate-500 transition-colors hover:text-slate-200 disabled:cursor-default disabled:hover:text-slate-500"
              >
                <X className="h-2.5 w-2.5" />
              </button>
            </span>
          ))}
        </div>
      )}

      {view.explanation && (
        <p className="px-3 pt-2 text-[11px] leading-relaxed text-slate-400">{view.explanation}</p>
      )}

      {!superseded && (
        <div className="flex flex-wrap items-center gap-1.5 px-3 py-2">
          {marked.size > 0 ? (
            <>
              <button
                type="button"
                disabled={busy || editing}
                onClick={() => onMark?.(view.chart_id, [...marked])}
                className="rounded-md bg-indigo-600 px-2.5 py-1 text-[10px] font-medium text-white transition-colors hover:bg-indigo-700 disabled:opacity-50"
              >
                Hide the {marked.size} point{marked.size === 1 ? '' : 's'} you marked
              </button>
              <button
                type="button"
                disabled={busy || editing}
                onClick={() => setMarked(new Set())}
                className="rounded border border-slate-700 px-2 py-1 text-[10px] text-slate-400 transition-colors hover:text-slate-200 disabled:opacity-50"
              >
                Clear marks
              </button>
            </>
          ) : (
            <span className="text-[10px] text-slate-500">
              {onMark ? 'Click the chart to mark what to hide, or just say it.' : `Drawn from ${view.row_count} rows in ${view.source_name}.`}
            </span>
          )}
        </div>
      )}

      {superseded && (
        <p className="px-3 py-2 text-[10px] text-slate-500">
          A newer version of this chart is below.
        </p>
      )}

      {view.dax && (
        <div className="border-t border-slate-800 px-3 py-1.5">
          <button
            type="button"
            onClick={() => setShowDax((open) => !open)}
            className="flex items-center gap-1 text-[10px] text-slate-500 transition-colors hover:text-slate-300"
          >
            <ChevronDown className={`h-3 w-3 ${showDax ? '' : '-rotate-90'}`} />
            Power BI query
          </button>
          {showDax && (
            <pre className="mt-1.5 overflow-auto rounded border border-slate-800 bg-slate-900 p-2 text-[10px] leading-relaxed text-slate-300">
              {view.dax}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

/**
 * Turns the flat point list into what each recharts chart needs. Rows are keyed
 * by the x value so one click can mark every series at that position, and the
 * point ids stay beside the rows because a column could be named anything.
 */
function prepare(chart: ChartResult) {
  const names = chart.series_names.length > 0 ? chart.series_names : [''];
  const dataKeys = names.map((name) => `s:${name}`);
  const measureName = chart.spec.y?.name ?? 'Count';

  const rows: Row[] = [];
  const rowIds: string[][] = [];
  const seen = new Map<string, number>();

  for (const point of chart.points) {
    const key = String(point.x);
    let position = seen.get(key);
    if (position === undefined) {
      position = rows.length;
      seen.set(key, position);
      rows.push({ x: point.x });
      rowIds.push([]);
    }
    const row = rows[position];
    if (row) row[`s:${point.series ?? ''}`] = point.y;
    rowIds[position]?.push(point.id);
  }

  const scatter = names.map((name) => ({
    name,
    points: chart.points
      .filter((point) => (point.series ?? '') === name)
      .map((point) => ({
        pid: point.id,
        x: Number(point.x),
        y: point.y ?? 0,
      })),
  }));

  const pie = chart.points.map((point) => ({
    pid: point.id,
    name: String(point.x),
    value: point.y ?? 0,
  }));

  return { rows, rowIds, dataKeys, names, scatter, pie, measureName };
}
