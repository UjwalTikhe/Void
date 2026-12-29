import { Card, CardContent } from '@/components/ui/Card';
import { DataMark } from '@/components/ui/icons/datasetMarks';
import type { MarkName } from '@/components/ui/icons/datasetMarks';
import { DatasetProfile } from '../types/dataset.types';

export function SummaryCards({ profile }: { profile: DatasetProfile }) {
  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const cards: { label: string; value: string; mark: MarkName }[] = [
    { label: 'Rows', value: profile.row_count.toLocaleString(), mark: 'rows' },
    { label: 'Columns', value: profile.column_count.toLocaleString(), mark: 'columns' },
    { label: 'Numerical', value: profile.numerical_count.toString(), mark: 'numeric' },
    { label: 'Categorical', value: profile.categorical_count.toString(), mark: 'categorical' },
    { label: 'Datetime', value: profile.datetime_count.toString(), mark: 'datetime' },
    { label: 'Missing %', value: `${profile.missing_cells_percentage.toFixed(1)}%`, mark: 'missing' },
    { label: 'Duplicates %', value: `${profile.duplicate_percentage.toFixed(1)}%`, mark: 'duplicates' },
    { label: 'Memory', value: formatBytes(profile.memory_usage_bytes), mark: 'memory' },
  ];

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-4">
      {cards.map((card) => (
        <Card key={card.label} className="overflow-hidden">
          <CardContent className="p-4 flex flex-col items-center justify-center text-center h-full gap-2">
            <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-slate-500/10 text-white">
              <DataMark name={card.mark} className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xl font-bold text-slate-100 leading-none mb-1">{card.value}</p>
              <p className="text-xs font-medium text-slate-400">{card.label}</p>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}
