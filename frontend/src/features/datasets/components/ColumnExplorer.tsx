import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Search, Hash, Type, Shield, FileText } from 'lucide-react';
import type { ColumnProfile } from '../types/dataset.types';
import { Badge } from '@/components/ui/Badge';
import { DataMark } from '@/components/ui/icons/datasetMarks';

export function ColumnExplorer({ columns }: { columns: ColumnProfile[] }) {
  const [searchTerm, setSearchTerm] = useState('');
  const [expandedCol, setExpandedCol] = useState<string | null>(null);

  const filteredColumns = columns.filter(c => c.name.toLowerCase().includes(searchTerm.toLowerCase()));

  const toggleExpand = (name: string) => {
    setExpandedCol(expandedCol === name ? null : name);
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'numerical': return <DataMark name="numeric" className="w-4 h-4 text-white" />;
      case 'categorical': return <DataMark name="categorical" className="w-4 h-4 text-white" />;
      case 'datetime': return <DataMark name="datetime" className="w-4 h-4 text-white" />;
      case 'boolean': return <Shield className="w-4 h-4 text-white" />;
      case 'id': return <Hash className="w-4 h-4 text-white" />;
      case 'text': return <FileText className="w-4 h-4 text-white" />;
      default: return <Type className="w-4 h-4 text-white" />;
    }
  };

  const formatNumber = (val: number | null | undefined): string => {
    if (val === null || val === undefined) return '—';
    return Number.isInteger(val) ? val.toLocaleString() : val.toFixed(2);
  };

  return (
    <div className="flex flex-col h-full bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
      <div className="p-4 border-b border-slate-800 flex justify-between items-center bg-slate-900/50">
        <h3 className="text-lg font-semibold text-slate-100">Column Explorer</h3>
        <div className="w-64 relative">
          <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            placeholder="Search columns..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            aria-label="Search columns"
            className="w-full pl-9 pr-3 py-1.5 bg-slate-950 border border-slate-700 rounded-md text-sm text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
        </div>
      </div>

      <div className="flex-1 overflow-auto max-h-[600px]">
        <table className="w-full text-left text-sm border-collapse">
          <thead className="bg-slate-950/80 text-slate-400 sticky top-0 z-10">
            <tr>
              <th className="px-4 py-3 font-medium border-b border-slate-800 w-8" aria-label="Expand"></th>
              <th className="px-4 py-3 font-medium border-b border-slate-800">Column Name</th>
              <th className="px-4 py-3 font-medium border-b border-slate-800">Semantic Type</th>
              <th className="px-4 py-3 font-medium border-b border-slate-800 text-right">Missing %</th>
              <th className="px-4 py-3 font-medium border-b border-slate-800 text-right">Unique</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/50">
            {filteredColumns.map(col => (
              <React.Fragment key={col.name}>
                <tr
                  className={`hover:bg-slate-800/30 cursor-pointer transition-colors ${expandedCol === col.name ? 'bg-slate-800/30' : ''}`}
                  onClick={() => toggleExpand(col.name)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => e.key === 'Enter' && toggleExpand(col.name)}
                  aria-expanded={expandedCol === col.name}
                >
                  <td className="px-4 py-3">
                    {expandedCol === col.name ? <ChevronDown className="w-4 h-4 text-slate-400" /> : <ChevronRight className="w-4 h-4 text-slate-400" />}
                  </td>
                  <td className="px-4 py-3 font-medium text-slate-200">{col.name}</td>
                  <td className="px-4 py-3">
                    <span className="flex items-center gap-2">
                      {getTypeIcon(col.inferred_semantic_type)}
                      <span className="capitalize">{col.inferred_semantic_type}</span>
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <span className={col.missing_percentage > 5 ? 'text-red-400' : 'text-slate-400'}>
                      {col.missing_percentage.toFixed(1)}%
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right text-slate-400">{col.unique_count.toLocaleString()}</td>
                </tr>
                {expandedCol === col.name && (
                  <tr className="bg-slate-950/40">
                    <td colSpan={5} className="px-10 py-6 border-b-2 border-indigo-500/20">
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
                        <div>
                          <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Detailed Statistics</h4>
                          {col.numerical_stats && (
                            <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                              <div className="text-slate-400">Min: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.min)}</span></div>
                              <div className="text-slate-400">Max: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.max)}</span></div>
                              <div className="text-slate-400">Mean: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.mean)}</span></div>
                              <div className="text-slate-400">Std Dev: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.std)}</span></div>
                              <div className="text-slate-400">Median: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.median)}</span></div>
                              <div className="text-slate-400">Q25: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.q25)}</span></div>
                              <div className="text-slate-400">Q75: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.q75)}</span></div>
                              <div className="text-slate-400">Skewness: <span className="text-slate-200 float-right">{formatNumber(col.numerical_stats.skewness)}</span></div>
                              <div className="text-slate-400">Outliers: <span className="text-slate-200 float-right">{col.numerical_stats.outlier_count}</span></div>
                              <div className="text-slate-400">Zeros: <span className="text-slate-200 float-right">{col.numerical_stats.zero_count}</span></div>
                            </div>
                          )}
                          {col.categorical_stats && (
                            <div className="space-y-2 text-sm">
                              <div className="text-slate-400 mb-3">
                                {col.categorical_stats.category_count} categories
                                {col.categorical_stats.is_high_cardinality && (
                                  <Badge variant="warning" className="ml-2">High Cardinality</Badge>
                                )}
                              </div>
                              {col.categorical_stats.top_categories.slice(0, 5).map((cat) => (
                                <div key={cat.value} className="flex justify-between items-center">
                                  <span className="text-slate-300 truncate pr-4 max-w-[200px]" title={cat.value}>{cat.value || '(empty)'}</span>
                                  <div className="flex items-center gap-2">
                                    <div className="w-24 bg-slate-800 rounded-full h-1.5">
                                      <div className="bg-indigo-500 h-1.5 rounded-full" style={{ width: `${Math.min(cat.percentage, 100)}%` }} />
                                    </div>
                                    <span className="text-slate-500 text-xs w-16 text-right">{cat.count.toLocaleString()} ({cat.percentage.toFixed(1)}%)</span>
                                  </div>
                                </div>
                              ))}
                            </div>
                          )}
                          {col.datetime_stats && (
                            <div className="grid grid-cols-2 gap-x-4 gap-y-2 text-sm">
                              <div className="text-slate-400">Start: <span className="text-slate-200 float-right">{col.datetime_stats.min_date ?? '—'}</span></div>
                              <div className="text-slate-400">End: <span className="text-slate-200 float-right">{col.datetime_stats.max_date ?? '—'}</span></div>
                              <div className="text-slate-400">Range: <span className="text-slate-200 float-right">{col.datetime_stats.date_range_days ?? '—'} days</span></div>
                            </div>
                          )}
                        </div>
                        <div>
                          <h4 className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">Sample Values</h4>
                          <div className="flex flex-wrap gap-2">
                            {col.sample_values.map((val, i) => (
                              <Badge key={i} variant="neutral" className="bg-slate-900 font-mono text-xs max-w-[150px] truncate" title={String(val)}>
                                {String(val)}
                              </Badge>
                            ))}
                            {col.sample_values.length === 0 && <span className="text-slate-500 text-sm">No sample values available</span>}
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                )}
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
