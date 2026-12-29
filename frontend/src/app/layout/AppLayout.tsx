import { Outlet, useParams } from 'react-router-dom';
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels';
import { useQuery } from '@tanstack/react-query';
import { useLayoutStore } from '@/stores/useLayoutStore';
import { AppSidebar } from './AppSidebar';
import { AppHeader } from './AppHeader';
import { ChatPanel } from '@/features/chat';
import { useTheme } from '@/context/ThemeContext';
import { datasetApi } from '@/features/datasets/api/datasetApi';

export function AppLayout() {
  const { isSidebarCollapsed, isAiPanelOpen } = useLayoutStore();
  const { projectId } = useParams();
  const { effectiveTheme } = useTheme();

  // Fetch the project's datasets so the chat panel knows which one to query.
  const { data: datasets } = useQuery({
    queryKey: ['datasets', 'list', projectId],
    queryFn: () => projectId ? datasetApi.getDatasetsByProject(projectId) : Promise.resolve([]),
    enabled: !!projectId && isAiPanelOpen,
    staleTime: 30_000,
  });
  const latestDataset = datasets?.[0];

  return (
    <div className={`h-screen w-screen flex flex-col overflow-hidden ${effectiveTheme === 'dark' ? 'bg-slate-950 text-slate-100' : 'bg-gray-50 text-gray-900'}`}>
      <AppHeader />
      
      <div className="flex-1 overflow-hidden">
        <PanelGroup direction="horizontal" autoSaveId="datamentor-layout">
          {!isSidebarCollapsed && (
            <>
              <Panel defaultSize={16} minSize={12} maxSize={24} className={effectiveTheme === 'dark' ? 'bg-slate-900 border-r border-slate-800' : 'bg-white border-r border-gray-200'}>
                <AppSidebar />
              </Panel>
              <PanelResizeHandle className="w-1 bg-transparent hover:bg-indigo-500/50 active:bg-indigo-500 transition-colors cursor-col-resize z-10" />
            </>
          )}

          <Panel defaultSize={56} minSize={35} className={`relative flex flex-col h-full overflow-hidden ${effectiveTheme === 'dark' ? 'bg-slate-950' : 'bg-gray-50'}`}>
            <div className="flex-1 overflow-y-auto p-6">
              <Outlet />
            </div>
          </Panel>

          {isAiPanelOpen && (
            <>
              <PanelResizeHandle className="w-1 bg-transparent hover:bg-indigo-500/50 active:bg-indigo-500 transition-colors cursor-col-resize z-10" />
              <Panel defaultSize={28} minSize={20} maxSize={45} className={effectiveTheme === 'dark' ? 'bg-slate-900 border-l border-slate-800' : 'bg-white border-l border-gray-200'}>
                <ChatPanel
                  projectId={projectId}
                  datasetId={latestDataset?.id}
                  datasetName={latestDataset?.original_filename}
                />
              </Panel>
            </>
          )}
        </PanelGroup>
      </div>
    </div>
  );
}
