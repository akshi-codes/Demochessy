import { useEffect, useState } from 'react';

type Stage = 'democracy' | 'strike' | 'writing' | 'done';

const FINAL_INSERT = 'chess';

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') {
    return false;
  }
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * Plays once on load: "Democracy" -> strikes out "crac" -> writes "chess" -> "Demochessy".
 */
export function BrandWordmark({ className = 'text-[17px] sm:text-xl' }: { className?: string }) {
  const [stage, setStage] = useState<Stage>(() => (prefersReducedMotion() ? 'done' : 'democracy'));
  const [typedCount, setTypedCount] = useState<number>(() =>
    prefersReducedMotion() ? FINAL_INSERT.length : 0,
  );

  useEffect(() => {
    if (stage === 'done') return;

    const timers: number[] = [];
    timers.push(window.setTimeout(() => setStage('strike'), 650));
    timers.push(window.setTimeout(() => setStage('writing'), 1350));

    for (let i = 1; i <= FINAL_INSERT.length; i += 1) {
      timers.push(window.setTimeout(() => setTypedCount(i), 1400 + i * 95));
    }

    timers.push(window.setTimeout(() => setStage('done'), 2050));

    return () => {
      for (const id of timers) window.clearTimeout(id);
    };
    // Run once on initial mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const showOldLetters = stage === 'democracy' || stage === 'strike';
  const isStruck = stage === 'strike';
  const isWriting = stage === 'writing' || stage === 'done';

  return (
    <span
      aria-label="Demochessy"
      className={`font-display font-extrabold tracking-[-0.04em] leading-none select-none inline-flex items-baseline whitespace-nowrap ${className}`}
    >
      <span className="text-slate-50">Demo</span>

      {showOldLetters && (
        <span
          className={`relative inline-block transition-all duration-300 ${
            isStruck ? 'text-slate-500' : 'text-slate-50'
          }`}
        >
          crac
          <span
            aria-hidden="true"
            className="absolute left-0 top-[54%] h-[2.5px] bg-red-400 rounded-full transition-[width] duration-300 ease-out"
            style={{ width: isStruck ? '100%' : '0%' }}
          />
        </span>
      )}

      {isWriting && (
        <span className="text-slate-300 italic inline-flex items-baseline">
          {FINAL_INSERT.slice(0, typedCount)}
          {stage === 'writing' && typedCount < FINAL_INSERT.length && (
            <span
              aria-hidden="true"
              className="inline-block w-[2px] h-[0.82em] bg-emerald-400 ml-[1px] align-baseline animate-pulse"
            />
          )}
        </span>
      )}

      <span className={isWriting ? 'text-slate-300 italic' : 'text-slate-50'}>y</span>
    </span>
  );
}
