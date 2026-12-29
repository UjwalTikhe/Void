import type { ReactNode } from 'react';
import { motion } from 'framer-motion';

interface SceneProps {
  id: string;
  index: number;
  kicker: string;
  title: string;
  meaning?: ReactNode;
  children: ReactNode;
}

export function Scene({ id, index, kicker, title, meaning, children }: SceneProps) {
  return (
    <section id={id} className="relative scroll-mt-6">
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ once: true, margin: '-60px' }}
        transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      >
        <div className="relative overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/40 p-5 sm:p-6">
          <span
            aria-hidden
            className="pointer-events-none absolute -top-7 right-2 select-none text-[7rem] font-bold leading-none text-slate-100/[0.035]"
          >
            {index}
          </span>

          <div className="relative">
            <p className="text-[11px] uppercase tracking-[0.18em] text-slate-500">{kicker}</p>
            <h3 className="mt-1.5 text-lg font-semibold text-slate-100 sm:text-xl">{title}</h3>

            {meaning && (
              <p className="mt-3 border-l-2 border-indigo-500/60 pl-3 text-sm leading-relaxed text-slate-300">
                {meaning}
              </p>
            )}

            <div className="mt-5">{children}</div>
          </div>
        </div>
      </motion.div>
    </section>
  );
}

export function SceneNote({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs leading-relaxed text-slate-400">
      {children}
    </p>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/60 px-4 py-3">
      <p className="text-[11px] uppercase tracking-[0.14em] text-slate-500">{label}</p>
      <p className="mt-1 text-lg font-semibold text-slate-100">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function Chip({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'warn' | 'bad' | 'good' | 'info' }) {
  const tones = {
    neutral: 'border-slate-700 bg-slate-900 text-slate-300',
    info: 'border-indigo-500/30 bg-indigo-500/10 text-indigo-200',
    good: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200',
    warn: 'border-amber-500/30 bg-amber-500/10 text-amber-200',
    bad: 'border-red-500/30 bg-red-500/10 text-red-200',
  };
  return (
    <span className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${tones[tone]}`}>
      {children}
    </span>
  );
}
