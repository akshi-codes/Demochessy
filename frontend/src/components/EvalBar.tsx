import { Skull } from 'lucide-react';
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
      {/* Horizontal bar for mobile / tablet (< lg) */}
      <div className="lg:hidden w-full max-w-[600px] mx-auto">
        <div className="relative h-6 w-full rounded-lg overflow-hidden border border-borderline bg-zinc-900">
          <div
            className="absolute inset-y-0 left-0 bg-slate-100 transition-[width] duration-500 ease-out"
            style={{ width: `${whitePct}%` }}
          />
          <div className="absolute inset-0 flex items-center justify-between px-2.5 text-[11px] font-mono font-bold pointer-events-none">
            <span className={championLeading ? 'text-slate-900' : 'text-slate-100'}>
              {championLeading ? label : ''}
            </span>
            <span className="text-[10px] uppercase tracking-wider text-slate-400 mix-blend-difference">
              Eval
            </span>
            <span className={!championLeading ? 'text-slate-100' : 'text-slate-900'}>
              {!championLeading ? label : ''}
            </span>
          </div>
        </div>
      </div>

      {/* Vertical bar for laptop / desktop (lg+) */}
      <div className="hidden lg:flex flex-col items-center gap-1.5 self-stretch py-0.5">
        <div className="relative w-7 flex-1 min-h-[360px] max-h-[600px] rounded-lg overflow-hidden border border-borderline bg-zinc-900 flex flex-col">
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

      {/* Blunder Toast Banner */}
      {blunderAlert && (
        <div
          key={blunderAlert.id}
          role="status"
          aria-live="assertive"
          className="fixed bottom-4 left-1/2 -translate-x-1/2 z-40 w-[calc(100%-1.5rem)] max-w-md bg-red-950/95 border border-urgent/80 text-red-100 rounded-xl px-3.5 py-2.5 shadow-2xl flex items-center gap-2.5"
        >
          <Skull className="w-5 h-5 text-urgent shrink-0" />
          <div className="flex-1 min-w-0">
            <div className="text-xs font-bold tracking-wide text-red-200 uppercase">
              Massive Blunder
            </div>
            <div className="text-xs font-mono text-white truncate">
              {blunderAlert.moveSan} ({formatBlunderDelta(blunderAlert.evalDelta, blunderAlert.evalScore)}) ·{' '}
              {blunderAlert.votes} votes
            </div>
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
