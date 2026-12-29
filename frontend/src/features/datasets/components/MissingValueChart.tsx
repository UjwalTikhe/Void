import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { ColumnProfile } from '../types/dataset.types';

export function MissingValueChart({ columns }: { columns: ColumnProfile[] }) {
  const data = columns
    .filter(col => col.missing_percentage > 0)
    .sort((a, b) => b.missing_percentage - a.missing_percentage)
    .map(col => ({
      name: col.name.length > 15 ? col.name.substring(0, 15) + '...' : col.name,
      fullName: col.name,
      missing: Number(col.missing_percentage.toFixed(2)),
      count: col.missing_count
    }));

  if (data.length === 0) {
    return (
      <div className="h-64 flex items-center justify-center text-slate-400 text-sm">
        No missing values found in this dataset.
      </div>
    );
  }

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          layout="vertical"
          data={data}
          margin={{ top: 5, right: 30, left: 40, bottom: 5 }}
        >
          <CartesianGrid strokeDasharray="3 3" horizontal={true} vertical={false} stroke="#334155" />
          <XAxis type="number" domain={[0, 100]} stroke="#94a3b8" fontSize={12} tickFormatter={(val) => `${val}%`} />
          <YAxis dataKey="name" type="category" stroke="#94a3b8" fontSize={12} width={100} />
          <Tooltip<number, string>
            cursor={{fill: '#1e293b'}}
            contentStyle={{ backgroundColor: '#0f172a', borderColor: '#1e293b', borderRadius: '0.5rem', color: '#f1f5f9' }}
            formatter={(value, _name, props) => [`${value}% (${props.payload.count} rows)`, 'Missing']}
            labelFormatter={(label, payload) => payload?.[0]?.payload?.fullName || label}
          />
          <Bar dataKey="missing" fill="#ef4444" radius={[0, 4, 4, 0]} barSize={20} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
