import React from 'react';
import { cn } from '@/utils/cn';

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'success' | 'warning' | 'error' | 'info' | 'neutral';
}

export function Badge({ className, variant = 'neutral', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-slate-400 focus:ring-offset-2',
        {
          'bg-green-500/15 text-green-400 border border-green-500/20': variant === 'success',
          'bg-amber-500/15 text-amber-400 border border-amber-500/20': variant === 'warning',
          'bg-red-500/15 text-red-400 border border-red-500/20': variant === 'error',
          'bg-blue-500/15 text-blue-400 border border-blue-500/20': variant === 'info',
          'bg-slate-800 text-slate-300 border border-slate-700': variant === 'neutral',
        },
        className
      )}
      {...props}
    />
  );
}
