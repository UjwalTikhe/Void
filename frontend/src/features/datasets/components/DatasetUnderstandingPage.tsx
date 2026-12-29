import { useState } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Loader2, Database, AlertCircle } from 'lucide-react';
import { datasetApi } from '../api/datasetApi';
import { useDatasetProfile } from '../hooks/useDatasetProfile';
import { SummaryCards } from './SummaryCards';
import { MissingValueChart } from './MissingValueChart';
import { ColumnExplorer } from './ColumnExplorer';
import { FeatureDistributionChart } from './FeatureDistributionChart';
import { CorrelationHeatmap } from './CorrelationHeatmap';
import { Button } from '@/components/ui/Button';
import { ProgressBar } from '@/components/ui/ProgressBar';
import { EmptyState } from '@/components/ui/EmptyState';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/Card';

export function DatasetUnderstandingPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const initialTaskId = (location.state as { taskId?: string } | null)?.taskId;
  const [activeTab, setActiveTab] = useState<'overview' | 'distributions' | 'correlations'>('overview');

  const { data: datasets, isLoading: loadingList } = useQuery({
    queryKey: ['datasets', 'list', projectId],
    queryFn: () => datasetApi.getDatasetsByProject(projectId!),
    enabled: !!projectId,
  });

  const latestDataset = datasets?.[0];
  const { metadata, profile, isLoading, isProfiling, profilingProgress, error } = useDatasetProfile(latestDataset?.id, initialTaskId);

  if (loadingList || (isLoading && !isProfiling)) {
    return <div className="flex justify-center p-12"><Loader2 className="w-8 h-8 animate-spin text-indigo-500" /></div>;
  }

  if (!latestDataset) {
    return (
      <EmptyState
        icon={Database}
        title="No dataset uploaded"
        description="Upload a dataset to start profiling and understanding your data."
        action={<Button onClick={() => navigate(`/projects/${projectId}/upload`)}>Upload Dataset</Button>}
      />
    );
  }

  if (isProfiling) {
    return (
      <div className="max-w-2xl mx-auto mt-20 text-center">
        <div className="w-16 h-16 bg-indigo-500/20 text-indigo-400 rounded-2xl flex items-center justify-center mx-auto mb-6">
          <Loader2 className="w-8 h-8 animate-spin" />
        </div>
        <h2 className="text-xl font-bold text-slate-100 mb-2">Profiling Dataset...</h2>
        <p className="text-slate-400 mb-8">We are analyzing your data structure, detecting anomalies, and calculating statistics.</p>
        <ProgressBar value={profilingProgress ?? undefined} max={100} className="w-full" />
      </div>
    );
  }

  if (error || !profile) {
    return (
      <div className="p-8 text-center bg-red-500/10 border border-red-500/20 rounded-xl max-w-2xl mx-auto mt-12">
        <AlertCircle className="w-12 h-12 text-red-500 mx-auto mb-4" />
        <h3 className="text-lg font-bold text-slate-100 mb-2">Profiling Failed</h3>
        <p className="text-red-400 mb-6 text-sm">There was an error generating the dataset profile. Please try uploading the dataset again.</p>
        <Button variant="secondary" onClick={() => navigate(`/projects/${projectId}/upload`)}>Try Again</Button>
      </div>
    );
  }

  return (
    <div className="space-y-6 pb-12">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-end gap-4">
        <div>
          <h2 className="text-xl font-bold text-slate-100">{metadata?.original_filename}</h2>
          <p className="text-sm text-slate-400 mt-1">
            Data Profile generated on {profile.created_at ? new Date(profile.created_at).toLocaleDateString() : '—'}
          </p>
        </div>
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-1 flex">
          <button
            onClick={() => setActiveTab('overview')}
            className={`px-4 py-1.5 text-sm font-medium rounded-md transition-colors ${activeTab === 'overview' ? 'bg-slate-800 text-slate-100' : 'text-slate-400 hover:text-slate-200'}`}
          >
            Overview
          </button>
          <button
            onClick={() => setActiveTab('distributions')}
            className={`px-4 py-1.5 text-sm font-medium rounded-md transition-colors ${activeTab === 'distributions' ? 'bg-slate-800 text-slate-100' : 'text-slate-400 hover:text-slate-200'}`}
          >
            Distributions
          </button>
          <button
            onClick={() => setActiveTab('correlations')}
            className={`px-4 py-1.5 text-sm font-medium rounded-md transition-colors ${activeTab === 'correlations' ? 'bg-slate-800 text-slate-100' : 'text-slate-400 hover:text-slate-200'}`}
          >
            Correlations
          </button>
        </div>
      </div>

      <SummaryCards profile={profile} />

      {activeTab === 'overview' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-1">
              <CardHeader>
                <CardTitle>Missing Values</CardTitle>
              </CardHeader>
              <CardContent>
                <MissingValueChart columns={profile.columns} />
              </CardContent>
            </Card>
            <div className="lg:col-span-2">
              <ColumnExplorer columns={profile.columns} />
            </div>
          </div>
        </div>
      )}

      {activeTab === 'distributions' && (
        <Card>
          <CardHeader>
            <CardTitle>Feature Distributions</CardTitle>
          </CardHeader>
          <CardContent>
            <FeatureDistributionChart columns={profile.columns} />
          </CardContent>
        </Card>
      )}

      {activeTab === 'correlations' && (
        <Card>
          <CardHeader>
            <CardTitle>Correlation Matrix</CardTitle>
          </CardHeader>
          <CardContent>
            <CorrelationHeatmap matrix={profile.correlation_matrix} />
          </CardContent>
        </Card>
      )}
    </div>
  );
}
