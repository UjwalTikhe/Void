import { Monitor, Moon, PanelLeft, PanelRight, Sun } from 'lucide-react';
import { useLayoutStore } from '@/stores/useLayoutStore';
import { useTheme } from '@/context/ThemeContext';
import { Button } from '@/components/ui/Button';

export function AppHeader() {
  const { toggleSidebar, toggleAiPanel, isSidebarCollapsed, isAiPanelOpen } = useLayoutStore();
  const { theme, effectiveTheme, setTheme } = useTheme();

  const cycleTheme = () => {
    setTheme(effectiveTheme === 'dark' ? 'light' : 'dark');
  };

  return (
    <header className="h-14 bg-slate-900 border-b border-slate-800 flex items-center justify-between px-4 shrink-0">
      <div className="flex items-center gap-4">
        <Button 
          variant="ghost" 
          size="sm" 
          onClick={toggleSidebar}
          className="text-slate-400 hover:text-slate-100 px-2"
          aria-label={isSidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          <PanelLeft className="w-5 h-5" />
        </Button>
      </div>
      
      <div className="flex items-center gap-2">
        <Button
          variant="ghost"
          size="sm"
          onClick={cycleTheme}
          className="text-slate-400 hover:text-slate-100 px-2.5"
          aria-label={`Switch to ${effectiveTheme === 'dark' ? 'light' : 'dark'} mode`}
          title={`Theme: ${theme} (click to toggle)`}
        >
          {theme === 'auto' ? (
            <Monitor className="w-4 h-4" />
          ) : effectiveTheme === 'dark' ? (
            <Sun className="w-4 h-4 text-amber-400" />
          ) : (
            <Moon className="w-4 h-4 text-indigo-600" />
          )}
        </Button>
        <Button 
          variant="ghost" 
          size="sm" 
          onClick={toggleAiPanel}
          className={isAiPanelOpen ? 'text-indigo-400 bg-indigo-500/10' : 'text-slate-400 hover:text-slate-100'}
          aria-label={isAiPanelOpen ? "Close assistant" : "Open assistant"}
        >
          <PanelRight className="w-5 h-5 mr-2" />
          Assistant
        </Button>
      </div>
    </header>
  );
}
