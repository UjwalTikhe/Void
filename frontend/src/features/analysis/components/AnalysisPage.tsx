import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { AlertCircle, ArrowRight, FileText, Loader2, PlayCircle, RefreshCw } from 'lucide-react';
import { datasetApi } from '@/features/datasets/api/datasetApi';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { ProgressBar } from '@/components/ui/ProgressBar';
import { Chip, Scene, SceneNote } from './story/Scene';
import { StageTabs, StoryRail, type Stage } from './story/StoryRail';
import { useActiveSection } from '@/lib/useActiveSection';
import { Term } from './story/Term';
import { QualityFairnessPanel } from './QualityFairnessPanel';
import { TargetConfirmation } from './TargetConfirmation';
import { ProblemsPanel } from './ProblemsPanel';
import { PreprocessingPanel } from './PreprocessingPanel';
import { RecommendationsPanel } from './RecommendationsPanel';
import { SensitivityPanel } from './SensitivityPanel';
import { useDecisionAnalysis } from '../hooks/useDecisionAnalysis';

export function AnalysisPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const navigate = useNavigate();
  const [requirement, setRequirement] = useState('');

  const { data: datasets, isLoading: loadingDatasets } = useQuery({
    queryKey: ['datasets', 'list', projectId],
    queryFn: () => datasetApi.getDatasetsByProject(projectId!),
    enabled: !!projectId,
  });

  const latestDataset = datasets?.[0];
  const {
    result,
    hasAnalysis,
    isRunning,
    progress,
    progressMessage,
    taskError,
    error,
    runAnalysis,
    isStarting,
  } = useDecisionAnalysis(projectId, latestDataset?.id);

  const startAnalysis = (targetColumn?: string | null) => {
    if (!latestDataset) return;
    runAnalysis({ targetColumn, requirement });
  };

  const stages = useMemo<Stage[]>(() => {
    if (!result) return [];
    const list: Stage[] = [];
    if (result.intent?.goal_statement) list.push({ id: 'stage-goal', label: 'Your goal' });
    if (result.quality) list.push({ id: 'stage-health', label: 'Data health' });
    list.push({ id: 'stage-target', label: 'What to predict' });
    list.push({ id: 'stage-problems', label: 'Problems found' });
    if (result.preprocessing_plan) list.push({ id: 'stage-prep', label: 'Preparing the data' });
    list.push({ id: 'stage-options', label: 'Your options' });
    if (result.sensitivity) list.push({ id: 'stage-stability', label: 'Would it change?' });
    list.push({ id: 'stage-next', label: 'Next step' });
    return list;
  }, [result]);

  const activeStage = useActiveSection(stages.map((stage) => stage.id));

  if (loadingDatasets) {
    return (
      <div className="flex justify-center p-12">
        <Loader2 className="h-8 w-8 animate-spin text-indigo-500" />
      </div>
    );
  }

  if (!latestDataset) {
    return (
      <EmptyState
        icon={PlayCircle}
        title="No dataset uploaded"
        description="Upload a file and let it finish profiling. The analysis reads that profile, so it needs it first."
        action={<Button onClick={() => navigate(`/projects/${projectId}/upload`)}>Upload Dataset</Button>}
      />
    );
  }

  if (error || taskError || result?.status === 'failed') {
    const message = result?.error || taskError || 'The analysis could not be completed. Please try again.';
    return (
      <div className="mx-auto mt-12 max-w-2xl rounded-2xl border border-red-500/25 bg-red-500/[0.06] p-8 text-center">
        <AlertCircle className="mx-auto mb-4 h-10 w-10 text-red-400" />
        <h2 className="text-lg font-semibold text-slate-100">The analysis stopped</h2>
        <p className="mt-2 text-sm leading-relaxed text-red-200/80">{String(message)}</p>
        <Button variant="secondary" className="mt-6" isLoading={isStarting} onClick={() => startAnalysis(result?.target_column)}>
          Try Again
        </Button>
      </div>
    );
  }

  if (isRunning) {
    return (
      <div className="mx-auto mt-16 max-w-xl">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8">
          <div className="flex items-center gap-3">
            <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
            <h2 className="text-lg font-semibold text-slate-100">Working through your data</h2>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-slate-400">
            {progressMessage ||
              'Reading the profile, checking quality, choosing what to predict, then ranking the algorithms that fit.'}
          </p>
          <ProgressBar value={progress ?? undefined} max={100} className="mt-6 w-full" />
          <p className="mt-3 text-xs text-slate-500">
            This usually takes a minute or two. You can leave the tab and come back — it keeps going.
          </p>
        </div>
      </div>
    );
  }

  if (!hasAnalysis || !result) {
    return (
      <div className="mx-auto max-w-3xl py-6">
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-6">
          <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500">Before you start</p>
          <h2 className="mt-1.5 text-xl font-semibold text-slate-100">Read your data and explain the options</h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-300">
            DataMentor will look at <span className="font-medium text-slate-100">{latestDataset.original_filename}</span>{' '}
            and walk you through what condition it is in, what you could predict with it, what to fix first, and which
            algorithms suit it. It stops at the recommendation.
          </p>

          <div className="mt-6">
            <label htmlFor="analysis-requirement" className="mb-2 block text-sm font-medium text-slate-300">
              What do you want out of this data? <span className="text-slate-500">(optional)</span>
            </label>
            <textarea
              id="analysis-requirement"
              value={requirement}
              onChange={(event) => setRequirement(event.target.value)}
              rows={4}
              placeholder="Write it the way you would say it out loud. For example: I want to know which customers are about to leave, and I need to be able to explain why to my manager."
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <p className="mt-2 text-xs leading-relaxed text-slate-500">
              Leave it blank and DataMentor will work out the target, the task type, and the priorities from the data
              itself.
            </p>
          </div>

          <SceneNote>
            No model is trained here and no accuracy, F1, or AUC numbers are reported. You get the reasoning and the
            preparation steps, so the decision stays yours.
          </SceneNote>

          <div className="mt-6 flex justify-end">
            <Button onClick={() => startAnalysis()} isLoading={isStarting} leftIcon={<PlayCircle className="h-4 w-4" />}>
              Run Decision Analysis
            </Button>
          </div>
        </div>
      </div>
    );
  }

  let sceneNumber = 0;
  const nextNumber = () => ++sceneNumber;

  return (
    <div className="pb-16">
      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <h2 className="text-2xl font-bold text-slate-100">Decision Analysis</h2>
          <p className="mt-1 text-sm text-slate-400">
            {latestDataset.original_filename} · engine {result.engine_version}
          </p>
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {result.problem_type && <Chip tone="info">{result.problem_type.replace(/_/g, ' ')}</Chip>}
            {result.target_column && <Chip>predicting: {result.target_column}</Chip>}
            <Chip tone="warn">
              <Term explain="This phase explains and recommends. It never trains a model and never reports accuracy, F1, or AUC.">
                recommendation only
              </Term>
            </Chip>
          </div>
        </div>
        <Button
          variant="secondary"
          isLoading={isStarting}
          leftIcon={<RefreshCw className="h-4 w-4" />}
          onClick={() => startAnalysis(result.target_column)}
        >
          Re-run Analysis
        </Button>
      </div>

      <StageTabs stages={stages} active={activeStage} />

      <div className="grid gap-7 lg:grid-cols-[168px_minmax(0,1fr)]">
        <StoryRail stages={stages} active={activeStage} />

        <div className="min-w-0 space-y-5">
          {result.intent?.goal_statement && (
            <Scene
              id="stage-goal"
              index={nextNumber()}
              kicker="Stage one"
              title="What you are trying to do"
              meaning={
                <>
                  Everything below follows from this. If it has misunderstood you, say it plainly in your own words and
                  re-run — that is what the box above is for.
                </>
              }
            >
              <p className="rounded-xl border border-slate-800 bg-slate-950/50 p-4 text-base leading-relaxed text-slate-200">
                {result.intent.goal_statement}
              </p>
              <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs">
                <span className="text-slate-500">
                  Task type <Chip tone="info">{result.intent.problem_type.replace(/_/g, ' ')}</Chip>
                </span>
                {result.intent.priority && (
                  <span className="text-slate-500">
                    You seem to care most about{' '}
                    <Chip>{result.intent.priority.replace(/_/g, ' ')}</Chip>
                  </span>
                )}
              </div>
              {result.intent.constraints.length > 0 && (
                <div className="mt-4">
                  <p className="mb-2 text-[11px] uppercase tracking-[0.14em] text-slate-500">Constraints it will respect</p>
                  <ul className="space-y-1">
                    {result.intent.constraints.map((constraint) => (
                      <li key={constraint} className="text-sm text-slate-300">{constraint}</li>
                    ))}
                  </ul>
                </div>
              )}
            </Scene>
          )}

          {result.quality && (
            <Scene
              id="stage-health"
              index={nextNumber()}
              kicker="Stage two"
              title="How healthy is this data?"
              meaning="Read this before you trust any result. A model learns whatever the data says, including its mistakes."
            >
              <QualityFairnessPanel quality={result.quality} />
            </Scene>
          )}

          <Scene
            id="stage-target"
            index={nextNumber()}
            kicker={result.quality ? 'Stage three' : 'Stage two'}
            title="What are you predicting?"
            meaning="One column has to be the answer you want. Everything after this stage assumes it is the one below."
          >
            <TargetConfirmation
              result={result}
              datasetId={latestDataset.id}
              onRerun={(targetColumn) => startAnalysis(targetColumn)}
              isRerunning={isStarting}
            />
          </Scene>

          <Scene
            id="stage-problems"
            index={nextNumber()}
            kicker="What stands in the way"
            title="Problems found in the data"
            meaning="These are the things that quietly ruin results. Each one says what it damages if you skip it."
          >
            <ProblemsPanel problems={result.problems} />
          </Scene>

          {result.preprocessing_plan && (
            <Scene
              id="stage-prep"
              index={nextNumber()}
              kicker="Fixing it"
              title="How to prepare the data"
              meaning="An ordered list of fixes, in the sequence they should be applied. Your original file stays untouched."
            >
              <PreprocessingPanel plan={result.preprocessing_plan} preview={result.preprocessing_preview} />
            </Scene>
          )}

          <Scene
            id="stage-options"
            index={nextNumber()}
            kicker="The options"
            title="Which algorithms suit this problem"
            meaning={
              <>
                Ranked by fit to your data and your goal. This is an explanation of what would suit the problem —{' '}
                <span className="text-slate-200">nothing is trained and no accuracy is measured</span>.
              </>
            }
          >
            <RecommendationsPanel recommendations={result.recommendations} />
          </Scene>

          {result.sensitivity && (
            <Scene
              id="stage-stability"
              index={nextNumber()}
              kicker="Stress test"
              title="Would the answer change if your priorities changed?"
              meaning="If the top pick survives every priority, you can defend the choice. If it flips, the decision depends on what you value, not on the data."
            >
              <SensitivityPanel sensitivity={result.sensitivity} />
            </Scene>
          )}

          <Scene
            id="stage-next"
            index={nextNumber()}
            kicker="Where to go from here"
            title="Take this with you"
            meaning="Everything above is assembled into a report you can hand to someone who was not in this screen with you."
          >
            <div className="flex flex-col items-start justify-between gap-4 rounded-xl border border-slate-800 bg-slate-950/50 p-4 sm:flex-row sm:items-center">
              <div className="min-w-0">
                <p className="text-sm font-medium text-slate-200">Turn this analysis into a written report</p>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  Same findings, laid out for reading, with the preparation steps and the reasoning behind the ranking.
                </p>
              </div>
              <Link
                to={`/projects/${projectId}/report`}
                className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-indigo-500/40 bg-indigo-500/10 px-4 py-2 text-sm font-medium text-indigo-100 transition-colors hover:border-indigo-400/60 hover:bg-indigo-500/15"
              >
                <FileText className="h-4 w-4" />
                Open report
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </Scene>
        </div>
      </div>
    </div>
  );
}
