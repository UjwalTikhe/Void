import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { AlertCircle, CheckCircle2, Loader2, Plug, Play, Table2, Unplug } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { getApiErrorMessage } from '@/lib/apiError';
import { cn } from '@/utils/cn';
import {
  useConnectPowerBI,
  useDisconnectPowerBI,
  usePowerBIDatasets,
  usePowerBIQuery,
  usePowerBIReports,
  usePowerBISchema,
  usePowerBIStatus,
  usePowerBIWorkspaces,
} from '../hooks/usePowerBI';
import { LocalBIStudio } from './LocalBIStudio';

const ROW =
  'w-full rounded-lg border px-3 py-2 text-left text-sm transition-colors border-transparent hover:bg-slate-800/50';

function Notice({ kind, text, onDismiss }: { kind: 'ok' | 'error'; text: string; onDismiss: () => void }) {
  return (
    <div
      className={cn(
        'mb-6 flex items-start gap-3 rounded-xl border px-4 py-3 text-sm',
        kind === 'ok' ? 'border-emerald-500/25 bg-emerald-500/[0.06] text-emerald-100' : 'border-red-500/25 bg-red-500/[0.06] text-red-100',
      )}
    >
      {kind === 'ok' ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
      <p className="min-w-0 flex-1 leading-relaxed">{text}</p>
      <button type="button" onClick={onDismiss} className="shrink-0 text-xs text-slate-400 hover:text-slate-200">
        Dismiss
      </button>
    </div>
  );
}

function SetupCard({ missing, redirectUri, hint }: { missing: string[]; redirectUri: string; hint: string | null }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-6 sm:p-8">
      <h3 className="text-lg font-semibold text-slate-100">Power BI is not set up on this server yet</h3>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
        {hint ??
          'DataMentor talks to Power BI through an app you register in Azure. Until that exists there is nothing to connect to, so this page stays honest instead of showing a button that cannot work.'}
      </p>

      <ol className="mt-6 space-y-4 text-sm">
        <li>
          <p className="font-medium text-slate-200">1. Register an app in Azure Entra ID</p>
          <p className="mt-1 leading-relaxed text-slate-400">
            Entra ID → App registrations → New registration. Give it any name, and set the supported account types to
            your own directory.
          </p>
        </li>
        <li>
          <p className="font-medium text-slate-200">2. Add this redirect URI as a Web platform</p>
          <code className="mt-1.5 block break-all rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-slate-300">
            {redirectUri}
          </code>
        </li>
        <li>
          <p className="font-medium text-slate-200">3. Grant the delegated permission “Power BI Service”</p>
          <p className="mt-1 leading-relaxed text-slate-400">
            API permissions → Add a permission → Power BI Service → Delegated. This is what lets DataMentor read your
            workspaces and run queries as you.
          </p>
        </li>
        <li>
          <p className="font-medium text-slate-200">4. Add these to backend/.env</p>
          <div className="mt-1.5 space-y-1">
            {missing.map((name) => (
              <code key={name} className="block rounded-lg border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-slate-300">
                {name}=
              </code>
            ))}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-slate-500">
            The client secret belongs in the environment only. It is never sent to the browser and never stored in the
            frontend.
          </p>
        </li>
        <li>
          <p className="font-medium text-slate-200">5. Restart the backend</p>
          <p className="mt-1 leading-relaxed text-slate-400">This page will then offer a real sign-in.</p>
        </li>
      </ol>
    </div>
  );
}

function ConnectCard({
  onConnect,
  isConnecting,
  needsReconnect,
  reconnectHint,
}: {
  onConnect: () => void;
  isConnecting: boolean;
  needsReconnect: boolean;
  reconnectHint: string | null;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-6 sm:p-8">
      <h3 className="text-lg font-semibold text-slate-100">
        {needsReconnect ? 'Your Power BI sign-in needs authorising again' : 'Connect your Power BI account'}
      </h3>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
        {needsReconnect && reconnectHint ? reconnectHint + ' ' : ''}
        You will be sent to Microsoft to sign in, then brought straight back here. DataMentor keeps only the access
        token, encrypted on the server — it never sees your password, and it never stores your credentials in the
        browser.
      </p>
      <ul className="mt-4 space-y-1.5 text-sm text-slate-400">
        <li>· Browse the workspaces, datasets, and reports you already have.</li>
        <li>· Ask the assistant for a chart in plain language; it writes the DAX and runs it against your dataset.</li>
        <li>· Nothing is written back to Power BI. Reads and queries only.</li>
      </ul>
      <div className="mt-6">
        <Button onClick={onConnect} isLoading={isConnecting} leftIcon={<Plug className="h-4 w-4" />}>
          {needsReconnect ? 'Authorise Again' : 'Connect Power BI'}
        </Button>
      </div>
    </div>
  );
}

function ListError({ error, fallback }: { error: unknown; fallback: string }) {
  return <p className="rounded-lg border border-red-500/25 bg-red-500/[0.06] px-3 py-2 text-xs text-red-200/90">{getApiErrorMessage(error, fallback)}</p>;
}

export function PowerBIPage() {
  const [mode, setMode] = useState<'local' | 'cloud'>('local');

  return (
    <div className="pb-16">
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-100">BI Studio</h2>
          <p className="mt-1 max-w-2xl text-sm text-slate-400">
            Interactive on-device graphs where you can mark bars or points, send them to the assistant, edit the
            working DataFrame directly with Undo/Redo, and redraw live.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-800 bg-slate-900/60 p-1 text-xs">
          <button
            type="button"
            onClick={() => setMode('local')}
            className={cn(
              'rounded-md px-3 py-1.5 font-medium transition-colors',
              mode === 'local' ? 'bg-indigo-600 text-white' : 'text-slate-400 hover:text-slate-200',
            )}
          >
            Local BI Studio
          </button>
          <button
            type="button"
            onClick={() => setMode('cloud')}
            className={cn(
              'rounded-md px-3 py-1.5 font-medium transition-colors',
              mode === 'cloud' ? 'bg-slate-700 text-white' : 'text-slate-400 hover:text-slate-200',
            )}
          >
            Cloud Power BI (Optional)
          </button>
        </div>
      </div>

      {mode === 'local' ? <LocalBIStudio /> : <CloudPowerBIPanel />}
    </div>
  );
}

function CloudPowerBIPanel() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { data: status, isLoading: loadingStatus, error: statusError } = usePowerBIStatus();
  const connect = useConnectPowerBI();
  const disconnect = useDisconnectPowerBI();

  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [datasetId, setDatasetId] = useState<string | null>(null);
  const [dax, setDax] = useState('');
  const [notice, setNotice] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null);
  const runQuery = usePowerBIQuery();

  useEffect(() => {
    const failed = searchParams.get('error');
    if (searchParams.get('connected')) {
      const account = searchParams.get('account');
      setNotice({ kind: 'ok', text: `Power BI account connected${account ? ` as ${account}` : ''}.` });
      setSearchParams({}, { replace: true });
    } else if (failed) {
      setNotice({ kind: 'error', text: failed });
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const connected = !!status?.connected;
  const workspaces = usePowerBIWorkspaces(connected);
  const datasets = usePowerBIDatasets(connected ? workspaceId : null);
  const reports = usePowerBIReports(connected ? workspaceId : null);
  const schema = usePowerBISchema(connected ? workspaceId : null, datasetId);

  const firstTable = schema.data?.tables[0]?.name;
  useEffect(() => {
    if (firstTable && !dax.trim()) setDax(`EVALUATE TOPN(10, '${firstTable}')`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firstTable]);

  if (loadingStatus) {
    return (
      <div className="flex items-center gap-3 p-10 text-slate-400">
        <Loader2 className="h-5 w-5 animate-spin text-indigo-400" />
        <p className="text-sm">Checking the Power BI connection…</p>
      </div>
    );
  }

  if (statusError || !status) {
    return (
      <EmptyState
        icon={AlertCircle}
        title="The connection could not be checked"
        description={getApiErrorMessage(statusError, 'The server did not answer. Try again in a moment.')}
      />
    );
  }

  const firstRow = runQuery.data?.rows[0];
  const columns = firstRow ? Object.keys(firstRow) : [];

  return (
    <div>
      <div className="mb-6 flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <h3 className="text-lg font-semibold text-slate-100">Cloud Power BI Connector (Legacy OAuth)</h3>
          <p className="mt-1 max-w-2xl text-sm text-slate-400">
            Optional read-only Azure Entra connection for remote Power BI workspaces.
          </p>
        </div>
        {connected && (
          <Button
            variant="secondary"
            size="sm"
            className="shrink-0"
            isLoading={disconnect.isPending}
            leftIcon={<Unplug className="h-4 w-4" />}
            onClick={() => disconnect.mutate()}
          >
            Disconnect
          </Button>
        )}
      </div>

      {notice && <Notice kind={notice.kind} text={notice.text} onDismiss={() => setNotice(null)} />}

      {!status.configured && (
        <SetupCard missing={status.missing_env_vars} redirectUri={status.redirect_uri} hint={status.setup_hint} />
      )}

      {status.configured && !connected && (
        <ConnectCard
          onConnect={() => connect.mutate()}
          isConnecting={connect.isPending}
          needsReconnect={status.needs_reconnect}
          reconnectHint={status.setup_hint}
        />
      )}

      {connected && (
        <>
          <div className="mb-6 rounded-2xl border border-slate-800 bg-slate-900/40 p-5">
            <dl className="grid gap-x-6 gap-y-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="min-w-0">
                <dt className="text-[11px] uppercase tracking-[0.12em] text-slate-500">Signed in as</dt>
                <dd className="mt-1 truncate text-sm text-slate-200">{status.account ?? 'your Power BI account'}</dd>
              </div>
              <div className="min-w-0">
                <dt className="text-[11px] uppercase tracking-[0.12em] text-slate-500">Tenant</dt>
                <dd className="mt-1 truncate text-sm text-slate-400">{status.tenant_id ?? '—'}</dd>
              </div>
              <div className="min-w-0">
                <dt className="text-[11px] uppercase tracking-[0.12em] text-slate-500">Token renews by</dt>
                <dd className="mt-1 truncate text-sm text-slate-400">
                  {status.expires_at
                    ? new Date(status.expires_at).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
                    : '—'}
                </dd>
              </div>
              <div className="min-w-0">
                <dt className="text-[11px] uppercase tracking-[0.12em] text-slate-500">Permission</dt>
                <dd className="mt-1 truncate text-sm text-slate-400" title={status.scope ?? undefined}>
                  {status.scope ? 'Power BI Service (read)' : '—'}
                </dd>
              </div>
            </dl>
          </div>

          <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
            <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
              <h3 className="px-1 pb-3 text-sm font-semibold text-slate-100">Workspaces</h3>
              {workspaces.isLoading && (
                <p className="flex items-center gap-2 px-1 text-xs text-slate-500">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading from Power BI…
                </p>
              )}
              {workspaces.error && <ListError error={workspaces.error} fallback="The workspaces could not be loaded." />}
              {workspaces.data?.length === 0 && (
                <p className="px-1 text-xs leading-relaxed text-slate-500">
                  This account can see no workspaces. In Power BI, a workspace is created when you save a report or a
                  dataset somewhere shared.
                </p>
              )}
              <ul className="space-y-1">
                {workspaces.data?.map((workspace) => (
                  <li key={workspace.id}>
                    <button
                      type="button"
                      onClick={() => {
                        setWorkspaceId(workspace.id);
                        setDatasetId(null);
                        runQuery.reset();
                      }}
                      className={cn(ROW, workspace.id === workspaceId && 'border-slate-700 bg-slate-800/60 text-slate-100')}
                    >
                      <span className="block truncate">{workspace.name}</span>
                      {workspace.is_read_only && (
                        <span className="block text-xs text-slate-500">Read only for you</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </section>

            <div className="min-w-0 space-y-6">
              {!workspaceId && (
                <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-sm text-slate-400">
                  Pick a workspace on the left to see its datasets and reports.
                </div>
              )}

              {workspaceId && (
                <>
                  <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                    <h3 className="px-1 pb-3 text-sm font-semibold text-slate-100">Datasets</h3>
                    {datasets.isLoading && (
                      <p className="flex items-center gap-2 px-1 text-xs text-slate-500">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading datasets…
                      </p>
                    )}
                    {datasets.error && <ListError error={datasets.error} fallback="The datasets could not be loaded." />}
                    {datasets.data?.length === 0 && (
                      <p className="px-1 text-xs leading-relaxed text-slate-500">This workspace has no datasets.</p>
                    )}
                    <ul className="grid gap-1 sm:grid-cols-2">
                      {datasets.data?.map((dataset) => (
                        <li key={dataset.id}>
                          <button
                            type="button"
                            onClick={() => {
                              setDatasetId(dataset.id);
                              runQuery.reset();
                            }}
                            className={cn(ROW, dataset.id === datasetId && 'border-slate-700 bg-slate-800/60 text-slate-100')}
                          >
                            <span className="block truncate">{dataset.name}</span>
                            {dataset.tables.length > 0 && (
                              <span className="block truncate text-xs text-slate-500">
                                {dataset.tables.length} table{dataset.tables.length === 1 ? '' : 's'}
                              </span>
                            )}
                          </button>
                        </li>
                      ))}
                    </ul>
                  </section>

                  <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                    <h3 className="px-1 pb-3 text-sm font-semibold text-slate-100">Reports</h3>
                    {reports.isLoading && (
                      <p className="flex items-center gap-2 px-1 text-xs text-slate-500">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading reports…
                      </p>
                    )}
                    {reports.error && <ListError error={reports.error} fallback="The reports could not be loaded." />}
                    {reports.data?.length === 0 && (
                      <p className="px-1 text-xs leading-relaxed text-slate-500">This workspace has no reports.</p>
                    )}
                    <ul className="grid gap-1 sm:grid-cols-2">
                      {reports.data?.map((report) => (
                        <li key={report.id}>
                          {report.web_url ? (
                            <a
                              href={report.web_url}
                              target="_blank"
                              rel="noreferrer"
                              className={cn(ROW, 'block truncate text-slate-300 hover:text-slate-100')}
                            >
                              {report.name}
                            </a>
                          ) : (
                            <span className={cn(ROW, 'block truncate text-slate-400')}>{report.name}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </section>
                </>
              )}

              {workspaceId && datasetId && (
                <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                  <div className="flex items-center gap-2 px-1 pb-3">
                    <Table2 className="h-4 w-4 text-slate-500" />
                    <h3 className="text-sm font-semibold text-slate-100">What is inside this dataset</h3>
                  </div>
                  {schema.isLoading && (
                    <p className="flex items-center gap-2 px-1 text-xs text-slate-500">
                      <Loader2 className="h-3.5 w-3.5 animate-spin" /> Reading the tables and columns…
                    </p>
                  )}
                  {schema.error && <ListError error={schema.error} fallback="The dataset shape could not be read." />}
                  {schema.data && schema.data.tables.length === 0 && (
                    <p className="px-1 text-xs text-slate-500">Power BI returned no tables for this dataset.</p>
                  )}
                  <div className="space-y-3">
                    {schema.data?.tables.map((table) => (
                      <div key={table.name} className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
                        <p className="text-xs font-medium text-slate-200">{table.name}</p>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {table.columns.map((column) => (
                            <span
                              key={column.name}
                              className="rounded border border-slate-800 bg-slate-950 px-1.5 py-0.5 text-[11px] text-slate-400"
                              title={column.data_type ?? undefined}
                            >
                              {column.name}
                              {column.data_type && <span className="ml-1 text-slate-600">{column.data_type}</span>}
                            </span>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                  {schema.data?.truncated && (
                    <p className="mt-3 px-1 text-xs text-slate-500">
                      Only the first tables are listed, so this stays quick on large models.
                    </p>
                  )}
                </section>
              )}

              {workspaceId && datasetId && (
                <section className="rounded-2xl border border-slate-800 bg-slate-900/40 p-4">
                  <h3 className="px-1 pb-1 text-sm font-semibold text-slate-100">Run a query</h3>
                  <p className="px-1 pb-3 text-xs leading-relaxed text-slate-500">
                    This is the same channel the assistant uses. Write DAX yourself, or ask in the chat and it will
                    write it for you.
                  </p>
                  <textarea
                    value={dax}
                    onChange={(event) => setDax(event.target.value)}
                    rows={3}
                    spellCheck={false}
                    placeholder="EVALUATE TOPN(10, 'Table')"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                  <div className="mt-3 flex items-center gap-3">
                    <Button
                      size="sm"
                      disabled={!dax.trim()}
                      isLoading={runQuery.isPending}
                      leftIcon={<Play className="h-4 w-4" />}
                      onClick={() => runQuery.mutate({ workspaceId, datasetId, dax: dax.trim() })}
                    >
                      Run Query
                    </Button>
                    {runQuery.data && (
                      <span className="text-xs text-slate-500">
                        {runQuery.data.row_count} row{runQuery.data.row_count === 1 ? '' : 's'} returned
                      </span>
                    )}
                  </div>
                  {runQuery.error && (
                    <div className="mt-3">
                      <ListError error={runQuery.error} fallback="The query could not be run." />
                    </div>
                  )}
                  {runQuery.data && runQuery.data.rows.length === 0 && (
                    <p className="mt-3 px-1 text-xs text-slate-500">
                      The query ran, but it matched no rows.
                    </p>
                  )}
                  {runQuery.data && runQuery.data.rows.length > 0 && (
                    <div className="mt-4 overflow-hidden rounded-xl border border-slate-800">
                      <div className="max-h-80 overflow-auto">
                        <table className="w-full border-collapse text-left text-xs">
                          <thead className="sticky top-0 bg-slate-900">
                            <tr>
                              {columns.map((column) => (
                                <th
                                  key={column}
                                  className="border-b border-slate-800 px-3 py-2 font-medium uppercase tracking-[0.08em] text-slate-500"
                                >
                                  {column}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {runQuery.data.rows.map((row, index) => (
                              <tr key={index} className="odd:bg-slate-950/40">
                                {columns.map((column) => (
                                  <td key={column} className="border-b border-slate-800/70 px-3 py-1.5 text-slate-300">
                                    {row[column] === null || row[column] === undefined ? '—' : String(row[column])}
                                  </td>
                                ))}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </section>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
