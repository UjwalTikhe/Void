import { usePowerBIDatasets, usePowerBIStatus, usePowerBIWorkspaces } from '@/features/powerbi/hooks/usePowerBI';

interface PowerBISourcePickerProps {
  workspaceId: string;
  datasetId: string;
  onChange: (workspaceId: string, datasetId: string) => void;
}

/**
 * Chooses which Power BI dataset the assistant reads. It only appears once an
 * account is really connected, so nothing here can promise data it cannot get.
 */
export function PowerBISourcePicker({ workspaceId, datasetId, onChange }: PowerBISourcePickerProps) {
  const { data: status } = usePowerBIStatus();
  const connected = !!status?.connected;
  const { data: workspaces } = usePowerBIWorkspaces(connected);
  const { data: datasets } = usePowerBIDatasets(connected && workspaceId ? workspaceId : null);

  if (!connected) return null;

  const selectClass =
    'w-full rounded border border-slate-700 bg-slate-800 px-1.5 py-1 text-[10px] text-slate-200 ' +
    'focus:outline-none focus:ring-1 focus:ring-indigo-500';

  return (
    <div className="mb-2 rounded-md border border-slate-800 bg-slate-950 p-2">
      <div className="flex items-center justify-between">
        <span className="text-[10px] text-slate-400">Chart source</span>
        {workspaceId && datasetId && (
          <button
            type="button"
            onClick={() => onChange('', '')}
            className="text-[10px] text-slate-500 transition-colors hover:text-slate-200"
          >
            Use the uploaded file
          </button>
        )}
      </div>

      <div className="mt-1.5 grid grid-cols-2 gap-1.5">
        <select
          aria-label="Power BI workspace"
          value={workspaceId}
          onChange={(event) => onChange(event.target.value, '')}
          className={selectClass}
        >
          <option value="">Uploaded file</option>
          {(workspaces ?? []).map((workspace) => (
            <option key={workspace.id} value={workspace.id}>
              {workspace.name}
            </option>
          ))}
        </select>

        <select
          aria-label="Power BI dataset"
          value={datasetId}
          disabled={!workspaceId}
          onChange={(event) => onChange(workspaceId, event.target.value)}
          className={`${selectClass} disabled:opacity-50`}
        >
          <option value="">{workspaceId ? 'Pick a dataset' : 'No workspace'}</option>
          {(datasets ?? []).map((dataset) => (
            <option key={dataset.id} value={dataset.id}>
              {dataset.name}
            </option>
          ))}
        </select>
      </div>

      {workspaceId && !datasetId && (
        <p className="mt-1.5 text-[10px] text-slate-500">Pick a dataset to chart Power BI data.</p>
      )}
      {workspaceId && datasetId && (
        <p className="mt-1.5 text-[10px] text-slate-500">Charts will be read from Power BI.</p>
      )}
    </div>
  );
}
