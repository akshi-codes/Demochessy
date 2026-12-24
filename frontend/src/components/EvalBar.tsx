import { evalToWhitePct, formatEvalScore } from '../utils/evalFormat';

interface EvalBarProps {
  evalScore: number;
  orientation: 'white' | 'black';
}

export function EvalBar({ evalScore, orientation }: EvalBarProps) {
  const whitePct = evalToWhitePct(evalScore);
  const label = formatEvalScore(evalScore);
  const championLeading = evalScore >= 0;

  return (
    <>
      {/* Phone/tablet horizontal bar — pure visual bar, zero text */}
      <div className="lg:hidden w-full max-w-[600px] mx-auto">
        <div
          aria-label="Evaluation bar"
          className="relative h-2.5 w-full rounded-full overflow-hidden border border-borderline bg-zinc-900"
        >
          <div
            className="absolute inset-y-0 left-0 bg-slate-100 transition-[width] duration-500 ease-out"
            style={{ width: `${whitePct}%` }}
          />
        </div>
      </div>

      {/* Laptop/desktop vertical bar */}
      <div className="hidden lg:flex flex-col items-center self-stretch py-0.5">
        <div className="relative w-6 flex-1 min-h-[360px] max-h-[600px] rounded-lg overflow-hidden border border-borderline bg-zinc-900">
          <div
            className={`absolute inset-x-0 bg-slate-100 transition-[height] duration-500 ease-out ${
              orientation === 'white' ? 'bottom-0' : 'top-0'
            }`}
            style={{ height: `${whitePct}%` }}
          />
          <span
            className={`absolute inset-x-0 text-center font-mono text-[10px] font-bold px-0.5 pointer-events-none ${
              (orientation === 'white' ? championLeading : !championLeading)
                ? 'bottom-1.5 text-slate-900'
                : 'top-1.5 text-slate-100'
            }`}
          >
            {label}
          </span>
        </div>
      </div>
    </>
  );
}
