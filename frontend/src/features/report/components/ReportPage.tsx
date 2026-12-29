import { useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { isAxiosError } from 'axios';
import { AlertCircle, ArrowRight, Download, FileText, Loader2, Printer, Upload } from 'lucide-react';
import { datasetApi } from '@/features/datasets/api/datasetApi';
import { analysisApi } from '@/features/analysis/api/analysisApi';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { getApiErrorMessage } from '@/lib/apiError';
import { jumpToSection, useActiveSection } from '@/lib/useActiveSection';
import { cn } from '@/utils/cn';
import { reportApi } from '../api/reportApi';
import { ReportSectionView } from './ReportSectionView';

const slug = (value: string) => value.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'report';

function Meta({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-[11px] uppercase tracking-[0.12em] text-slate-500">{label}</dt>
      <dd className="mt-1 truncate text-sm text-slate-200" title={value}>
        {value}
      </dd>
    </div>
  );
}

function Contents({ ids, titles, active }: { ids: string[]; titles: string[]; active: string }) {
  return (
    <nav aria-label="Report contents" className="hidden lg:block">
      <div className="sticky top-0 pt-1">
        <p className="mb-3 text-[11px] uppercase tracking-[0.18em] text-slate-500">Contents</p>
        <ol className="space-y-0.5">
          {ids.map((id, index) => (
            <li key={id}>
              <button
                type="button"
                onClick={() => jumpToSection(id)}
                className={cn(
                  'flex w-full items-start gap-2 border-l-2 py-1.5 pl-3 pr-2 text-left text-xs transition-colors',
                  id === active
                    ? 'border-indigo-400 font-medium text-slate-100'
                    : 'border-slate-800 text-slate-500 hover:border-slate-600 hover:text-slate-300',
                )}
              >
                <span className="tabular-nums text-slate-600">{String(index + 1).padStart(2, '0')}</span>
                <span className="leading-snug">{titles[index]}</span>
              </button>
            </li>
          ))}
        </ol>
      </div>
    </nav>
  );
}

export function ReportPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [busy, setBusy] = useState<'markdown' | 'print' | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const { data: datasets, isLoading: loadingDatasets } = useQuery({
    queryKey: ['datasets', 'list', projectId],
    queryFn: () => datasetApi.getDatasetsByProject(projectId!),
    enabled: !!projectId,
  });

  const latestDataset = datasets?.[0];

  const {
    data: report,
    isLoading,
    isFetching,
    error,
    refetch,
  } = useQuery({
    queryKey: ['report', latestDataset?.id],
    queryFn: () => reportApi.getReport(latestDataset!.id),
    enabled: !!latestDataset,
    retry: false,
  });

  const status = isAxiosError(error) ? error.response?.status : undefined;
  const sectionIds = report?.sections.map((section) => `report-${section.id}`) ?? [];
  const active = useActiveSection(sectionIds);

  // A 409 covers both "still running" and "it failed". Only the first one can
  // change on its own, so ask the analysis which of the two it is before
  // offering a retry.
  const analysisQuery = useQuery({
    queryKey: ['report', 'analysis-state', latestDataset?.id],
    queryFn: () => analysisApi.getDecisionResult(latestDataset!.id),
    enabled: !!latestDataset && status === 409,
    retry: false,
    staleTime: 0,
  });
  const stillRunning = (analysisQuery.data?.status ?? 'running') !== 'failed';

  const exportAs = async (kind: 'markdown' | 'print') => {
    if (!latestDataset || !report) return;
    setBusy(kind);
    setExportError(null);
    try {
      if (kind === 'markdown') {
        const name = `${slug(report.project_name)}-${slug(report.dataset_name)}-analysis.md`;
        await reportApi.downloadMarkdown(latestDataset.id, name);
      } else {
        await reportApi.printHtml(latestDataset.id);
      }
    } catch (exportFailure) {
      setExportError(getApiErrorMessage(exportFailure, 'The export could not be prepared. Please try again.'));
    } finally {
      setBusy(null);
    }
  };

  if (loadingDatasets || (latestDataset && isLoading)) {
    return (
      <div className="mx-auto max-w-3xl py-10">
        <div className="flex items-center gap-3 text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
          <p className="text-sm">Assembling the report from the stored analysis…</p>
        </div>
      </div>
    );
  }

  if (!latestDataset) {
    return (
      <EmptyState
        icon={Upload}
        title="No dataset uploaded"
        description="The report is written from a finished analysis, and the analysis needs a dataset first."
        action={<Button onClick={() => navigate(`/projects/${projectId}/upload`)}>Upload Dataset</Button>}
      />
    );
  }

  if (error) {
    const message = getApiErrorMessage(error, 'The report could not be loaded.');
    const analysisLink = (
      <Link
        to={`/projects/${projectId}/analysis`}
        className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-4 py-2 text-sm font-medium text-indigo-100 transition-colors hover:border-indigo-400/60 hover:bg-indigo-500/15"
      >
        <FileText className="h-4 w-4" />
        Go to Analysis
        <ArrowRight className="h-4 w-4" />
      </Link>
    );

    if (status === 404) {
      return (
        <EmptyState icon={FileText} title="Nothing to report yet" description={message} action={analysisLink} />
      );
    }

    const heading =
      status !== 409
        ? 'The report could not be loaded'
        : stillRunning
          ? 'The report is not ready yet'
          : 'The analysis did not complete';

    return (
      <div className="mx-auto mt-12 max-w-2xl rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center">
        <AlertCircle className={cn('mx-auto mb-4 h-9 w-9', status === 409 && !stillRunning ? 'text-red-400' : 'text-amber-400')} />
        <h2 className="text-lg font-semibold text-slate-100">{heading}</h2>
        <p className="mt-2 text-sm leading-relaxed text-slate-400">{message}</p>
        {status === 409 && stillRunning && (
          <p className="mt-2 text-xs text-slate-500">It keeps running in the background. You can wait or come back later.</p>
        )}
        <div className="mt-6 flex justify-center gap-3">
          {status === 409 && stillRunning && (
            <Button
              variant="secondary"
              isLoading={isFetching}
              onClick={() => {
                refetch();
                analysisQuery.refetch();
              }}
            >
              Check Again
            </Button>
          )}
          {analysisLink}
        </div>
      </div>
    );
  }

  if (!report) return null;

  const titles = report.sections.map((section) => section.title);

  return (
    <div className="pb-20">
      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <h2 className="text-2xl font-bold text-slate-100">Report</h2>
          <p className="mt-1 text-sm text-slate-400">
            Written from the analysis of {report.dataset_name} · engine {report.engine_version}
          </p>
        </div>
        <div className="shrink-0">
          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              size="sm"
              isLoading={busy === 'markdown'}
              leftIcon={<Download className="h-4 w-4" />}
              onClick={() => exportAs('markdown')}
            >
              Download Markdown
            </Button>
            <Button
              variant="secondary"
              size="sm"
              isLoading={busy === 'print'}
              leftIcon={<Printer className="h-4 w-4" />}
              onClick={() => exportAs('print')}
            >
              Print / Save as PDF
            </Button>
          </div>
          {exportError && <p className="mt-2 text-xs text-red-300/90">{exportError}</p>}
        </div>
      </div>

      <div className="grid gap-8 lg:grid-cols-[190px_minmax(0,1fr)]">
        <Contents ids={sectionIds} titles={titles} active={active} />

        <div className="min-w-0">
          <header className="rounded-2xl border border-slate-800 bg-slate-900/40 p-6 sm:p-8">
            <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500">Decision analysis report</p>
            <h3 className="mt-2 text-2xl font-bold tracking-tight text-slate-100 sm:text-3xl">{report.title}</h3>
            <dl className="mt-6 grid gap-x-6 gap-y-4 border-t border-slate-800 pt-5 sm:grid-cols-2 lg:grid-cols-4">
              <Meta label="Project" value={report.project_name} />
              <Meta label="Dataset" value={report.dataset_name} />
              <Meta
                label="Generated"
                value={new Date(report.generated_at).toLocaleString(undefined, {
                  dateStyle: 'medium',
                  timeStyle: 'short',
                })}
              />
              <Meta label="Predicting" value={report.target_column ?? 'not confirmed'} />
            </dl>
          </header>

          <div className="mt-10">
            {report.sections.map((section, index) => (
              <ReportSectionView
                key={section.id}
                section={section}
                number={String(index + 1).padStart(2, '0')}
                isLast={index === report.sections.length - 1}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
