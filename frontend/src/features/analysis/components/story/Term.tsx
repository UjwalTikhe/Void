import type { ReactNode } from 'react';

export function Term({ explain, children }: { explain: string; children: ReactNode }) {
  return (
    <span className="group/t relative inline-flex align-baseline">
      <span
        tabIndex={0}
        className="cursor-help border-b border-dotted border-slate-500 outline-none focus-visible:border-indigo-400"
      >
        {children}
      </span>
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 w-60 max-w-[70vw] -translate-x-1/2 translate-y-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs leading-relaxed text-slate-300 opacity-0 shadow-xl transition duration-150 group-hover/t:translate-y-0 group-hover/t:opacity-100 group-focus-within/t:translate-y-0 group-focus-within/t:opacity-100"
      >
        {explain}
      </span>
    </span>
  );
}
