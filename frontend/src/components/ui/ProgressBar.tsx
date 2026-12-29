import { cn } from '@/utils/cn';

interface ProgressBarProps {
  value?: number;
  max?: number;
  showLabel?: boolean;
  className?: string;
}

export function ProgressBar({ value, max = 100, showLabel = true, className }: ProgressBarProps) {
  const isIndeterminate = value === undefined;
  const percentage = isIndeterminate ? 0 : Math.min(100, Math.max(0, (value / max) * 100));

  return (
    <div className={cn("w-full", className)}>
      {showLabel && (
        <div className="flex justify-between mb-1">
          <span className="text-xs font-medium text-slate-300">Progress</span>
          {!isIndeterminate && (
            <span className="text-xs font-medium text-slate-300">{Math.round(percentage)}%</span>
          )}
        </div>
      )}
      <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden">
        {isIndeterminate ? (
          <div className="bg-indigo-600 h-2.5 rounded-full w-1/3 animate-[indeterminate_1.2s_ease-in-out_infinite]"></div>
        ) : (
          <div
            className="bg-indigo-600 h-2.5 rounded-full transition-all duration-300 ease-in-out"
            style={{ width: `${percentage}%` }}
          ></div>
        )}
      </div>
    </div>
  );
}
