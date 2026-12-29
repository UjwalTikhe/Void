import { useCallback, useEffect, useMemo, useState } from 'react';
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
import {
  BarChart3,
  Download,
  Loader2,
  Redo2,
  RotateCcw,
  Send,
  Sparkles,
  Undo2,
  X,
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { toast } from 'sonner';
import { useTheme } from '@/context/ThemeContext';
import { useProjects } from '@/features/projects/hooks/useProjects';
import { datasetApi } from '@/features/datasets/api/datasetApi';
import { Button } from '@/components/ui/Button';
import { getApiErrorMessage } from '@/lib/apiError';
import {
  biStudioApi,
  type BIAggregateKind,
  type BIChartKind,
  type BIChartPoint,
  type BIChartResponse,
  type BISelection,
  type BISortKind,
  type BIStateResponse,
} from '../api/biStudioApi';

const CHART_MARGIN = { top: 12, right: 16, bottom: 4, left: 4 } as const;

function formatCompactTick(value: number | string): string {
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  const abs = Math.abs(n);
  if (abs >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1).replace(/\.0$/, '')}B`;
  if (abs >= 1_000_000) return `${(n / 1_000_000).toFixed(1).replace(/\.0$/, '')}M`;
  if (abs >= 1_000) return `${(n / 1_000).toFixed(1).replace(/\.0$/, '')}K`;
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

interface ChatLine {
  role: 'user' | 'assistant';
  text: string;
}

interface DatasetOption {
  id: string;
  filename: string;
  projectName: string;
}

export function LocalBIStudio() {
  const { effectiveTheme } = useTheme();
  const isLight = effectiveTheme === 'light';
  const themePalette = useMemo(
    () =>
      isLight
        ? {
            primary: '#4f46e5',
            primarySoft: '#818cf8',
            accent: '#0284c7',
            dim: 'rgba(99, 102, 241, 0.22)',
            marked: '#d97706',
            markedTop: '#f59e0b',
            markedStroke: '#92400e',
            pie: ['#4f46e5', '#0284c7', '#059669', '#7c3aed', '#db2777', '#d97706', '#64748b'],
            grid: '#e2e8f0',
            axis: '#64748b',
            surface: '#ffffff',
            cursorFill: 'rgba(79, 70, 229, 0.06)',
            tooltip: {
              backgroundColor: 'rgba(255, 255, 255, 0.96)',
              border: '1px solid #e2e8f0',
              borderRadius: '12px',
              boxShadow: '0 10px 30px -10px rgba(15, 23, 42, 0.16)',
              fontSize: 12,
              color: '#0f172a',
              padding: '8px 12px',
            },
            tooltipLabel: { color: '#475569', fontWeight: 600, marginBottom: 4 },
            tooltipItem: { color: '#0f172a', fontWeight: 500 },
          }
        : {
            primary: '#6366f1',
            primarySoft: '#818cf8',
            accent: '#38bdf8',
            dim: 'rgba(99, 102, 241, 0.28)',
            marked: '#d97706',
            markedTop: '#fbbf24',
            markedStroke: '#fef3c7',
            pie: ['#818cf8', '#38bdf8', '#34d399', '#a78bfa', '#f472b6', '#fbbf24', '#94a3b8'],
            grid: '#1e293b',
            axis: '#94a3b8',
            surface: '#0f172a',
            cursorFill: 'rgba(99, 102, 241, 0.12)',
            tooltip: {
              backgroundColor: 'rgba(15, 23, 42, 0.96)',
              border: '1px solid #334155',
              borderRadius: '12px',
              boxShadow: '0 12px 32px -8px rgba(0, 0, 0, 0.5)',
              fontSize: 12,
              color: '#f1f5f9',
              padding: '8px 12px',
            },
            tooltipLabel: { color: '#94a3b8', fontWeight: 600, marginBottom: 4 },
            tooltipItem: { color: '#f8fafc', fontWeight: 500 },
          },
    [isLight],
  );
  const { data: projects } = useProjects();
  const [datasets, setDatasets] = useState<DatasetOption[]>([]);
  const [loadingDatasets, setLoadingDatasets] = useState(false);
  const [datasetId, setDatasetId] = useState<string>('');

  const [state, setState] = useState<BIStateResponse | null>(null);
  const [chart, setChart] = useState<BIChartResponse | null>(null);
  const [busy, setBusy] = useState(false);

  const [kind, setKind] = useState<BIChartKind>('bar');
  const [xCol, setXCol] = useState('');
  const [yCol, setYCol] = useState('');
  const [aggregate, setAggregate] = useState<BIAggregateKind>('count');
  const [sort, setSort] = useState<BISortKind>('value_desc');
  const [limit, setLimit] = useState<number | null>(15);

  const [markedIds, setMarkedIds] = useState<Set<string>>(new Set());
  const [command, setCommand] = useState('');
  const [messages, setMessages] = useState<ChatLine[]>([
    {
      role: 'assistant',
      text: 'Pick a dataset above. Click any bar, slice, or point on the chart to mark it, then tell me what to change in the DataFrame (e.g. **remove marked rows**, **cap outliers**, **set Sales to 0**, **fill missing with median**, **undo**).',
    },
  ]);

  useEffect(() => {
    if (!projects?.length) return;
    let active = true;
    setLoadingDatasets(true);
    Promise.all(
      projects.map(async (p) => {
        try {
          const list = await datasetApi.getDatasetsByProject(p.id);
          return list.map((d) => ({
            id: d.id,
            filename: d.original_filename,
            projectName: p.name,
          }));
        } catch {
          return [];
        }
      }),
    )
      .then((groups) => {
        if (!active) return;
        const flat = groups.flat();
        setDatasets(flat);
        if (flat.length && !datasetId) {
          setDatasetId(flat[0]!.id);
        }
      })
      .finally(() => {
        if (active) setLoadingDatasets(false);
      });
    return () => {
      active = false;
    };
  }, [projects, datasetId]);

  const loadChart = useCallback(
    async (
      dsId: string,
      opts: {
        kind: BIChartKind;
        x_col: string;
        y_col: string;
        aggregate: BIAggregateKind;
        sort: BISortKind;
        limit: number | null;
      },
    ) => {
      if (!dsId || !opts.x_col || opts.kind === 'table') return;
      try {
        const res = await biStudioApi.buildChart(dsId, {
          kind: opts.kind,
          x_col: opts.x_col,
          y_col: opts.y_col || null,
          aggregate: opts.y_col ? opts.aggregate : 'count',
          sort: opts.sort,
          limit: opts.limit,
        });
        setChart(res);
      } catch (err) {
        toast.error(getApiErrorMessage(err, 'Could not build chart.'));
      }
    },
    [],
  );

  useEffect(() => {
    if (!datasetId) return;
    let active = true;
    setBusy(true);
    setMarkedIds(new Set());
    biStudioApi
      .getState(datasetId)
      .then((st) => {
        if (!active) return;
        setState(st);
        const defaultX = st.categorical_columns[0] ?? st.columns[0] ?? '';
        const defaultY = st.numeric_columns[0] ?? '';
        const defaultAgg: BIAggregateKind = defaultY ? 'sum' : 'count';
        setXCol(defaultX);
        setYCol(defaultY);
        setAggregate(defaultAgg);
        setMessages((prev) => [
          ...prev.slice(0, 1),
          {
            role: 'assistant',
            text: `Loaded **${st.filename}** (**${st.row_count.toLocaleString()} rows × ${st.column_count} cols**). Edits run on a safe working copy with Undo/Redo.`,
          },
        ]);
      })
      .catch((err) => toast.error(getApiErrorMessage(err, 'Could not load dataset.')))
      .finally(() => {
        if (active) setBusy(false);
      });
    return () => {
      active = false;
    };
  }, [datasetId]);

  useEffect(() => {
    if (!datasetId || !xCol) return;
    void loadChart(datasetId, { kind, x_col: xCol, y_col: yCol, aggregate, sort, limit });
  }, [datasetId, kind, xCol, yCol, aggregate, sort, limit, loadChart]);

  const selection = useMemo<BISelection | null>(() => {
    if (!chart || markedIds.size === 0) return null;
    const picked = chart.points.filter((p) => markedIds.has(p.id));
    if (!picked.length) return null;
    return {
      chart_kind: chart.kind,
      x_col: chart.x_col,
      y_col: chart.y_col ?? null,
      aggregate: chart.aggregate,
      point_labels: picked.map((p) => p.label),
      row_indices: picked.flatMap((p) => p.row_indices),
    };
  }, [chart, markedIds]);

  const togglePoint = (id: string) => {
    setMarkedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const applyCommand = async (rawCmd: string) => {
    const trimmed = rawCmd.trim();
    if (!trimmed || !datasetId) return;
    const tag = selection
      ? ` [Marked: ${selection.point_labels.slice(0, 3).join(', ')}${selection.point_labels.length > 3 ? '…' : ''} · ${selection.row_indices.length} rows]`
      : '';
    setMessages((prev) => [...prev, { role: 'user', text: trimmed + tag }]);
    setBusy(true);
    try {
      const res = await biStudioApi.mutate(datasetId, trimmed, selection);
      setState(res.state);
      setMessages((prev) => [...prev, { role: 'assistant', text: res.summary }]);
      if (res.changed) {
        setMarkedIds(new Set());
        const nextX = res.state.columns.includes(xCol) ? xCol : res.state.columns[0] ?? '';
        const nextY = res.state.columns.includes(yCol) ? yCol : '';
        if (nextX !== xCol) setXCol(nextX);
        if (nextY !== yCol) setYCol(nextY);
        await loadChart(datasetId, { kind, x_col: nextX, y_col: nextY, aggregate, sort, limit });
      }
    } catch (err) {
      toast.error(getApiErrorMessage(err, 'Mutation failed.'));
    } finally {
      setBusy(false);
    }
  };

  const runHistoryAction = async (action: 'undo' | 'redo' | 'reset') => {
    if (!datasetId) return;
    setBusy(true);
    try {
      const res = await biStudioApi[action](datasetId);
      setState(res.state);
      setMarkedIds(new Set());
      setMessages((prev) => [...prev, { role: 'assistant', text: res.summary }]);
      await loadChart(datasetId, { kind, x_col: xCol, y_col: yCol, aggregate, sort, limit });
    } catch (err) {
      toast.error(getApiErrorMessage(err, `Could not ${action}.`));
    } finally {
      setBusy(false);
    }
  };

  const renderChart = () => {
    if (!chart) {
      return (
        <div className="flex h-72 items-center justify-center text-sm text-slate-500">
          {loadingDatasets ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
          {datasets.length ? 'Select a column to render a graph.' : 'Upload a dataset in any project to start.'}
        </div>
      );
    }
    if (chart.warning) {
      return <div className="flex h-72 items-center justify-center text-sm text-amber-300">{chart.warning}</div>;
    }
    if (kind === 'table' || !chart.points.length) {
      return (
        <div className="flex h-72 items-center justify-center text-sm text-slate-400">
          Showing live data table below.
        </div>
      );
    }

    const hasMark = markedIds.size > 0;
    const fillFor = (p: BIChartPoint, fallback = themePalette.primary) =>
      markedIds.has(p.id) ? themePalette.marked : hasMark ? themePalette.dim : fallback;

    const tickStyle = { fill: themePalette.axis, fontSize: 11 };

    return (
      <ResponsiveContainer width="100%" height={336}>
        {kind === 'line' ? (
          <LineChart data={chart.points} margin={CHART_MARGIN} onClick={(s) => {
            const idx = s?.activeTooltipIndex;
            if (typeof idx === 'number' && chart.points[idx]) togglePoint(chart.points[idx]!.id);
          }}>
            <CartesianGrid vertical={false} strokeDasharray="4 4" stroke={themePalette.grid} />
            <XAxis dataKey="label" tick={tickStyle} axisLine={false} tickLine={false} dy={6} minTickGap={14} />
            <YAxis tick={tickStyle} axisLine={false} tickLine={false} tickFormatter={formatCompactTick} width={48} />
            <Tooltip
              contentStyle={themePalette.tooltip}
              labelStyle={themePalette.tooltipLabel}
              itemStyle={themePalette.tooltipItem}
              cursor={{ stroke: themePalette.primary, strokeWidth: 1, strokeDasharray: '4 4' }}
            />
            <Line
              type="monotone"
              dataKey="y"
              stroke={themePalette.accent}
              strokeWidth={2.6}
              isAnimationActive={false}
              activeDot={{ r: 6, fill: themePalette.accent, stroke: themePalette.surface, strokeWidth: 2 }}
              dot={(props) => {
                const p = props.payload as BIChartPoint;
                const marked = markedIds.has(p.id);
                return (
                  <circle
                    key={p.id}
                    cx={props.cx}
                    cy={props.cy}
                    r={marked ? 6.5 : 4}
                    fill={marked ? themePalette.markedTop : themePalette.accent}
                    stroke={marked ? themePalette.markedStroke : themePalette.surface}
                    strokeWidth={2}
                    style={{ cursor: 'pointer' }}
                  />
                );
              }}
            />
          </LineChart>
        ) : kind === 'area' ? (
          <AreaChart data={chart.points} margin={CHART_MARGIN} onClick={(s) => {
            const idx = s?.activeTooltipIndex;
            if (typeof idx === 'number' && chart.points[idx]) togglePoint(chart.points[idx]!.id);
          }}>
            <defs>
              <linearGradient id="biAreaGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={themePalette.primary} stopOpacity={isLight ? 0.28 : 0.34} />
                <stop offset="100%" stopColor={themePalette.primary} stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} strokeDasharray="4 4" stroke={themePalette.grid} />
            <XAxis dataKey="label" tick={tickStyle} axisLine={false} tickLine={false} dy={6} minTickGap={14} />
            <YAxis tick={tickStyle} axisLine={false} tickLine={false} tickFormatter={formatCompactTick} width={48} />
            <Tooltip
              contentStyle={themePalette.tooltip}
              labelStyle={themePalette.tooltipLabel}
              itemStyle={themePalette.tooltipItem}
              cursor={{ stroke: themePalette.primary, strokeWidth: 1, strokeDasharray: '4 4' }}
            />
            <Area
              type="monotone"
              dataKey="y"
              stroke={themePalette.primary}
              strokeWidth={2.5}
              fill="url(#biAreaGrad)"
              isAnimationActive={false}
              activeDot={{ r: 6, fill: themePalette.primary, stroke: themePalette.surface, strokeWidth: 2 }}
              dot={(props) => {
                const p = props.payload as BIChartPoint;
                const marked = markedIds.has(p.id);
                if (!marked && chart.points.length > 24) return <g key={p.id} />;
                return (
                  <circle
                    key={p.id}
                    cx={props.cx}
                    cy={props.cy}
                    r={marked ? 6 : 3.2}
                    fill={marked ? themePalette.markedTop : themePalette.primary}
                    stroke={marked ? themePalette.markedStroke : themePalette.surface}
                    strokeWidth={1.8}
                    style={{ cursor: 'pointer' }}
                  />
                );
              }}
            />
          </AreaChart>
        ) : kind === 'scatter' ? (
          <ScatterChart margin={CHART_MARGIN}>
            <CartesianGrid strokeDasharray="4 4" stroke={themePalette.grid} />
            <XAxis type="number" dataKey="x" name={chart.x_col} tick={tickStyle} axisLine={false} tickLine={false} tickFormatter={formatCompactTick} />
            <YAxis type="number" dataKey="y" name={chart.y_col ?? 'y'} tick={tickStyle} axisLine={false} tickLine={false} tickFormatter={formatCompactTick} width={48} />
            <Tooltip
              cursor={{ strokeDasharray: '4 4', stroke: themePalette.axis }}
              contentStyle={themePalette.tooltip}
              labelStyle={themePalette.tooltipLabel}
              itemStyle={themePalette.tooltipItem}
            />
            <Scatter data={chart.points} isAnimationActive={false} onClick={(entry) => {
              if (entry?.id) togglePoint(String(entry.id));
            }}>
              {chart.points.map((p) => (
                <Cell
                  key={p.id}
                  fill={fillFor(p, themePalette.accent)}
                  stroke={markedIds.has(p.id) ? themePalette.markedStroke : themePalette.surface}
                  strokeWidth={markedIds.has(p.id) ? 2 : 1.1}
                  style={{ cursor: 'pointer' }}
                />
              ))}
            </Scatter>
          </ScatterChart>
        ) : kind === 'pie' ? (
          <PieChart>
            <Tooltip
              contentStyle={themePalette.tooltip}
              labelStyle={themePalette.tooltipLabel}
              itemStyle={themePalette.tooltipItem}
            />
            {chart.points.length <= 10 && (
              <Legend
                iconType="circle"
                iconSize={8}
                wrapperStyle={{ fontSize: 11, color: themePalette.axis, paddingTop: 6 }}
              />
            )}
            <Pie
              data={chart.points}
              dataKey="y"
              nameKey="label"
              innerRadius={62}
              outerRadius={114}
              paddingAngle={2.5}
              cornerRadius={5}
              isAnimationActive={false}
              onClick={(entry) => {
                if (entry?.id) togglePoint(String(entry.id));
              }}
            >
              {chart.points.map((p, idx) => (
                <Cell
                  key={p.id}
                  fill={fillFor(p, themePalette.pie[idx % themePalette.pie.length]!)}
                  stroke={markedIds.has(p.id) ? themePalette.markedStroke : themePalette.surface}
                  strokeWidth={markedIds.has(p.id) ? 2.2 : 1.5}
                  style={{ cursor: 'pointer' }}
                />
              ))}
            </Pie>
          </PieChart>
        ) : (
          <BarChart data={chart.points} margin={CHART_MARGIN} onClick={(s) => {
            const idx = s?.activeTooltipIndex;
            if (typeof idx === 'number' && chart.points[idx]) togglePoint(chart.points[idx]!.id);
          }}>
            <defs>
              <linearGradient id="biBarGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={themePalette.primary} stopOpacity={1} />
                <stop offset="100%" stopColor={themePalette.primarySoft} stopOpacity={isLight ? 0.78 : 0.65} />
              </linearGradient>
              <linearGradient id="biBarMarkedGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={themePalette.markedTop} stopOpacity={1} />
                <stop offset="100%" stopColor={themePalette.marked} stopOpacity={0.9} />
              </linearGradient>
            </defs>
            <CartesianGrid vertical={false} strokeDasharray="4 4" stroke={themePalette.grid} />
            <XAxis dataKey="label" tick={tickStyle} axisLine={false} tickLine={false} dy={6} minTickGap={10} />
            <YAxis tick={tickStyle} axisLine={false} tickLine={false} tickFormatter={formatCompactTick} width={48} />
            <Tooltip
              contentStyle={themePalette.tooltip}
              labelStyle={themePalette.tooltipLabel}
              itemStyle={themePalette.tooltipItem}
              cursor={{ fill: themePalette.cursorFill, radius: 6 }}
            />
            <Bar dataKey="y" radius={[7, 7, 0, 0]} maxBarSize={48} isAnimationActive={false} style={{ cursor: 'pointer' }}>
              {chart.points.map((p) => (
                <Cell
                  key={p.id}
                  fill={
                    markedIds.has(p.id)
                      ? 'url(#biBarMarkedGrad)'
                      : hasMark
                        ? themePalette.dim
                        : 'url(#biBarGrad)'
                  }
                  stroke={markedIds.has(p.id) ? themePalette.markedStroke : 'none'}
                  strokeWidth={markedIds.has(p.id) ? 1.6 : 0}
                />
              ))}
            </Bar>
          </BarChart>
        )}
      </ResponsiveContainer>
    );
  };

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/50 p-3">
        <div className="flex flex-wrap items-center gap-2">
          <BarChart3 className="h-4 w-4 text-indigo-400" />
          <select
            value={datasetId}
            onChange={(e) => setDatasetId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-slate-100"
          >
            {datasets.length === 0 ? <option value="">No uploaded datasets</option> : null}
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>
                {d.projectName} / {d.filename}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" disabled={!state?.can_undo || busy} onClick={() => void runHistoryAction('undo')} leftIcon={<Undo2 className="h-3.5 w-3.5" />}>
            Undo
          </Button>
          <Button size="sm" variant="outline" disabled={!state?.can_redo || busy} onClick={() => void runHistoryAction('redo')} leftIcon={<Redo2 className="h-3.5 w-3.5" />}>
            Redo
          </Button>
          <Button size="sm" variant="outline" disabled={!state?.can_undo || busy} onClick={() => void runHistoryAction('reset')} leftIcon={<RotateCcw className="h-3.5 w-3.5" />}>
            Reset
          </Button>
          <Button
            size="sm"
            disabled={!state || busy}
            onClick={() => state && void biStudioApi.downloadCleanCsv(state.dataset_id, state.filename)}
            leftIcon={<Download className="h-3.5 w-3.5" />}
          >
            Export CSV
          </Button>
        </div>
      </div>

      {/* KPI Cards */}
      {state && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            ['Rows', state.row_count.toLocaleString()],
            ['Columns', String(state.column_count)],
            ['Missing', `${state.missing_percentage.toFixed(1)}%`],
            ['Duplicates', state.duplicate_rows.toLocaleString()],
            ['Marked Rows', selection ? selection.row_indices.length.toLocaleString() : '0'],
            ['Edits', String(state.undo_count)],
          ].map(([label, val]) => {
            const isHighlightedMark = label === 'Marked Rows' && Boolean(selection);
            return (
              <div
                key={label}
                className={
                  isHighlightedMark
                    ? 'rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-2.5'
                    : 'rounded-xl border border-slate-800 bg-slate-900/40 px-4 py-2.5'
                }
              >
                <p className={`text-[10px] font-semibold uppercase tracking-wider ${isHighlightedMark ? 'text-amber-300' : 'text-slate-500'}`}>
                  {label}
                </p>
                <p className={`mt-0.5 text-base font-bold tabular-nums ${isHighlightedMark ? 'text-amber-200' : 'text-slate-100'}`}>
                  {val}
                </p>
              </div>
            );
          })}
        </div>
      )}

      {/* Main Split: Chart + Live Table (left) | Marked-Selection Chat (right) */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
            <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
              <select value={kind} onChange={(e) => { setKind(e.target.value as BIChartKind); setMarkedIds(new Set()); }} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                {(['bar', 'line', 'area', 'scatter', 'pie', 'histogram', 'table'] as BIChartKind[]).map((k) => (
                  <option key={k} value={k}>{k.toUpperCase()}</option>
                ))}
              </select>
              <select value={xCol} onChange={(e) => { setXCol(e.target.value); setMarkedIds(new Set()); }} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                {state?.columns.map((c) => <option key={c} value={c}>X: {c}</option>)}
              </select>
              <select value={yCol} onChange={(e) => { setYCol(e.target.value); setMarkedIds(new Set()); }} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                <option value="">Y: (count)</option>
                {state?.columns.map((c) => <option key={c} value={c}>Y: {c}</option>)}
              </select>
              <select value={aggregate} onChange={(e) => setAggregate(e.target.value as BIAggregateKind)} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                {(['count', 'sum', 'mean', 'median', 'min', 'max'] as BIAggregateKind[]).map((a) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
              <select value={sort} onChange={(e) => setSort(e.target.value as BISortKind)} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                <option value="value_desc">Sort: High→Low</option>
                <option value="value_asc">Sort: Low→High</option>
                <option value="x">Sort: X Axis</option>
              </select>
              <select value={limit === null ? 'all' : String(limit)} onChange={(e) => setLimit(e.target.value === 'all' ? null : Number(e.target.value))} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-200">
                <option value="15">Top 15</option>
                <option value="25">Top 25</option>
                <option value="50">Top 50</option>
                <option value="all">All</option>
              </select>
              {markedIds.size > 0 && (
                <button type="button" onClick={() => setMarkedIds(new Set())} className="ml-auto inline-flex items-center gap-1 rounded bg-amber-500/15 px-2 py-1 text-amber-300 hover:bg-amber-500/25">
                  <X className="h-3 w-3" /> Clear mark
                </button>
              )}
            </div>
            {chart?.title && <p className="mb-2 text-sm font-semibold text-slate-200">{chart.title}</p>}
            {renderChart()}
          </div>

          {/* Live Data Table */}
          {state && (
            <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/40">
              <div className="flex items-center justify-between border-b border-slate-800 px-4 py-2 text-xs text-slate-400">
                <span>Live Working DataFrame Preview (first {Math.min(100, state.preview_rows.length)} of {state.row_count.toLocaleString()} rows)</span>
              </div>
              <div className="max-h-64 overflow-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-slate-950 text-slate-400">
                    <tr>
                      {state.columns.map((c) => (
                        <th key={c} className="whitespace-nowrap border-b border-slate-800 px-3 py-2 font-semibold">{c}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60 text-slate-200">
                    {state.preview_rows.map((row, rIdx) => (
                      <tr key={rIdx} className="hover:bg-slate-800/30">
                        {state.columns.map((c) => (
                          <td key={c} className="whitespace-nowrap px-3 py-1.5">
                            {row[c] === null || row[c] === undefined ? <span className="text-slate-600">null</span> : String(row[c])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Right: Marked-Selection Data Edit Chatbot */}
        <div className="flex h-[620px] flex-col rounded-2xl border border-slate-800 bg-slate-900/50 p-4">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            <h3 className="text-sm font-semibold text-slate-100">BI Data-Edit Assistant</h3>
          </div>

          <div className="mt-2.5 rounded-lg border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
            {selection
              ? `Pointing at: ${selection.point_labels.slice(0, 4).join(', ')}${selection.point_labels.length > 4 ? '…' : ''} (${selection.row_indices.length} rows)`
              : 'Click any bar, slice, or scatter dot to mark rows for the assistant.'}
          </div>

          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {([
              ['Remove marked', 'remove marked rows'],
              ['Keep marked', 'keep only marked rows'],
              ['Cap IQR', 'cap outliers'],
              ['Fill median', 'fill missing with median'],
              ['Inspect', 'inspect marked'],
            ] as const).map(([label, cmd]) => (
              <button
                key={label}
                type="button"
                disabled={busy || !datasetId}
                onClick={() => void applyCommand(cmd)}
                className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-[11px] font-medium text-slate-300 hover:border-indigo-500 hover:text-white disabled:opacity-40"
              >
                {label}
              </button>
            ))}
          </div>

          <div className="mt-3 flex-1 space-y-2.5 overflow-y-auto rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={
                  m.role === 'user'
                    ? 'ml-6 rounded-lg border border-indigo-500/30 bg-indigo-500/15 px-3 py-2 text-indigo-100'
                    : 'mr-4 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-slate-200'
                }
              >
                <ReactMarkdown>{m.text}</ReactMarkdown>
              </div>
            ))}
          </div>

          <form
            className="mt-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              const next = command;
              setCommand('');
              void applyCommand(next);
            }}
          >
            <input
              value={command}
              onChange={(e) => setCommand(e.target.value)}
              placeholder="e.g. remove marked rows, set Sales to 0…"
              className="min-w-0 flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-indigo-500 focus:outline-none"
            />
            <Button type="submit" size="sm" isLoading={busy} disabled={!command.trim() || !datasetId}>
              <Send className="h-3.5 w-3.5" />
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
