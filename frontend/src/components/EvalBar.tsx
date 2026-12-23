import type { BlunderAlert } from '../types';
import { evalToWhitePct, formatBlunderDelta, formatEvalScore } from '../utils/evalFormat';
import { CountryFlag } from './CountryFlag';

interface EvalBarProps {
  evalScore: number;
  orientation: 'white' | 'black';
  blunderAlert: BlunderAlert | null;
}

export function EvalBar({ evalScore, orientation, blunderAlert }: EvalBarProps) {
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

      {/* Minimal blunder toast */}
      {blunderAlert && (
        <div
          key={blunderAlert.id}
          role="status"
          aria-live="assertive"
          className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 w-[calc(100%-1.5rem)] max-w-sm bg-red-950/95 border border-urgent/70 text-red-100 rounded-xl px-3 py-2 shadow-2xl flex items-center justify-between gap-2.5"
        >
          <div className="text-xs font-mono truncate">
            <span className="text-urgent font-bold">Blunder</span>{' '}
            <span className="text-white font-semibold">{blunderAlert.moveSan}</span>{' '}
            <span className="text-red-200">
              {formatBlunderDelta(blunderAlert.evalDelta, blunderAlert.evalScore)}
            </span>
          </div>
          {blunderAlert.topCountries.length > 0 && (
            <div className="flex items-center gap-1 shrink-0">
              {blunderAlert.topCountries.slice(0, 3).map((code) => (
                <CountryFlag key={code} code={code} className="w-4 h-3 rounded-[2px]" />
              ))}
            </div>
          )}
        </div>
      )}
    </>
  );
}
