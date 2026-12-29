import React from 'react';

export function CorrelationHeatmap({ matrix }: { matrix: Record<string, Record<string, number>> | null }) {
  if (!matrix) {
    return <div className="p-8 text-center text-slate-400">No numerical columns available for correlation analysis.</div>;
  }

  const columns = Object.keys(matrix);
  
  if (columns.length === 0) {
    return <div className="p-8 text-center text-slate-400">No numerical columns available for correlation analysis.</div>;
  }

  // Cap at 15 columns for UI sanity in MVP
  const displayCols = columns.slice(0, 15);

  const getColor = (val: number) => {
    // Red for negative (-1 to 0), Blue for positive (0 to 1)
    if (val === 1) return 'bg-indigo-600 text-white';
    if (val > 0.8) return 'bg-indigo-500/80 text-white';
    if (val > 0.5) return 'bg-indigo-500/60 text-white';
    if (val > 0.2) return 'bg-indigo-500/40 text-slate-200';
    if (val > -0.2) return 'bg-slate-800 text-slate-400';
    if (val > -0.5) return 'bg-red-500/40 text-slate-200';
    if (val > -0.8) return 'bg-red-500/60 text-white';
    return 'bg-red-500/80 text-white';
  };

  return (
    <div className="overflow-x-auto">
      {columns.length > 15 && (
        <p className="text-xs text-amber-400 mb-4 bg-amber-500/10 inline-block px-3 py-1 rounded">
          Showing top 15 numerical features only.
        </p>
      )}
      <div className="inline-block min-w-full">
        <div className="grid" style={{ gridTemplateColumns: `auto repeat(${displayCols.length}, minmax(40px, 1fr))` }}>
          <div className="p-2"></div>
          {displayCols.map(col => (
            <div key={col} className="p-2 text-xs font-medium text-slate-400 truncate -rotate-45 origin-bottom-left h-24 flex items-end" title={col}>
              <span className="w-24 truncate">{col}</span>
            </div>
          ))}
          
          {displayCols.map(row => (
            <React.Fragment key={row}>
              <div className="p-2 text-xs font-medium text-slate-400 truncate text-right flex items-center justify-end" title={row}>
                {row.length > 15 ? row.substring(0,12) + '...' : row}
              </div>
              {displayCols.map(col => {
                const val = matrix[row]?.[col];
                if (val === undefined) return <div key={col} className="bg-slate-900 border border-slate-950"></div>;
                return (
                  <div 
                    key={col} 
                    className={`border border-slate-950 flex items-center justify-center text-[10px] transition-opacity hover:opacity-80 cursor-default ${getColor(val)}`}
                    title={`${row} & ${col}\nCorrelation: ${val.toFixed(2)}`}
                  >
                    {val.toFixed(2)}
                  </div>
                );
              })}
            </React.Fragment>
          ))}
        </div>
      </div>
    </div>
  );
}
