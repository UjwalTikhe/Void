import { cn } from '@/utils/cn';

export function SkeletonLine({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded bg-slate-800 h-4', className)} />;
}

export function SkeletonCard() {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 shadow-sm">
      <SkeletonLine className="w-1/3 mb-4 h-6" />
      <SkeletonLine className="w-full mb-2" />
      <SkeletonLine className="w-5/6 mb-4" />
      <div className="flex justify-between items-center mt-6">
        <SkeletonLine className="w-24 h-8 rounded-full" />
        <SkeletonLine className="w-20 h-4" />
      </div>
    </div>
  );
}

export function SkeletonTable({ rows = 5 }: { rows?: number }) {
  return (
    <div className="w-full border border-slate-800 rounded-lg overflow-hidden">
      <div className="bg-slate-800/50 p-4 flex gap-4">
        {[1, 2, 3, 4].map(i => <SkeletonLine key={i} className="flex-1 h-5" />)}
      </div>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="border-t border-slate-800 p-4 flex gap-4">
          {[1, 2, 3, 4].map(j => <SkeletonLine key={j} className="flex-1" />)}
        </div>
      ))}
    </div>
  );
}
