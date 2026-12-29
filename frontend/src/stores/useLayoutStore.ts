import { create } from 'zustand';

interface LayoutState {
  isSidebarCollapsed: boolean;
  isAiPanelOpen: boolean;
  toggleSidebar: () => void;
  toggleAiPanel: () => void;
  setAiPanelOpen: (open: boolean) => void;
}

export const useLayoutStore = create<LayoutState>((set) => ({
  isSidebarCollapsed: false,
  isAiPanelOpen: true,
  toggleSidebar: () => set((state) => ({ isSidebarCollapsed: !state.isSidebarCollapsed })),
  toggleAiPanel: () => set((state) => ({ isAiPanelOpen: !state.isAiPanelOpen })),
  setAiPanelOpen: (open) => set({ isAiPanelOpen: open }),
}));
