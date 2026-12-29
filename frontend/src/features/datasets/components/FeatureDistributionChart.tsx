import { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import type { ColumnProfile } from '../types/dataset.types';

export function FeatureDistributionChart({ columns }: { columns: ColumnProfile[] }) {
  const plottableCols = columns.filter(c => c.categorical_stats || c.numerical_stats);
  const [selectedCol, setSelectedCol] = useState(plottableCols[0]?.name || '');

  const colData = columns.find(c => c.name === selectedCol);

  let chartData: { name: string; value: number }[] = [];

  if (colData?.categorical_stats) {
    chartData = colData.categorical_stats.top_categories.map((cat) => ({
      name: cat.value.length > 20 ? cat.value.substring(0, 20) + '...' : cat.value,
      value: cat.count,
    }));
  } else if (colData?.numerical_stats) {
    const stats = colData.numerical_stats;
    chartData = [
      { name: 'Min', value: stats.min ?? 0 },
      { name: 'Q25', value: stats.q25 ?? 0 },
      { name: 'Median', value: stats.median ?? 0 },
      { name: 'Mean', value: stats.mean ?? 0 },
      { name: 'Q75', value: stats.q75 ?? 0 },
      { name: 'Max', value: stats.max ?? 0 },
    ];
  }

  if (plottableCols.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-slate-400 text-sm">
        No plottable features found in this dataset.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div>
        <label htmlFor="feature-select" className="block text-sm font-medium text-slate-300 mb-2">Select Feature</label>
        <select
          id="feature-select"
          value={selectedCol}
          onChange={(e) => setSelectedCol(e.target.value)}
          className="w-full max-w-sm rounded-md border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          {plottableCols.map(col => (
            <option key={col.name} value={col.name}>{col.name} ({col.inferred_semantic_type})</option>
          ))}
        </select>
      </div>

      <div className="h-80 w-full border border-slate-800 rounded-lg bg-slate-900/30 p-4">
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData} margin={{ top: 20, right: 30, left: 20, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#334155" />
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} angle={-45} textAnchor="end" />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip
                cursor={{ fill: '#1e293b' }}
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '0.5rem', color: '#f1f5f9' }}
              />
              <Bar dataKey="value" fill="#6366f1" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500">
            Select a feature to view its distribution
          </div>
        )}
      </div>
    </div>
  );
}
