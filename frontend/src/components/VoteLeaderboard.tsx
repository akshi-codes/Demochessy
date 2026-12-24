import { Bot, Flame } from 'lucide-react';
import type { CandidateMove, MoveRecord, Phase, Team, TickerEntry } from '../types';
import { CountryFlag } from './CountryFlag';

interface VoteLeaderboardProps {
  phase: Phase;
  turn: Team;
  canVoteNow: boolean;
  candidates: CandidateMove[];
  totalVotes: number;
  isDeadHeat: boolean;
  myVote: string | null;
  ticker: TickerEntry[];
  lastMove: MoveRecord | null;
  syncRate: number;
  syncVotesCast: number;
  onCastVote: (uci: string) => void;
}

export function VoteLeaderboard({
  phase,
  turn,
  canVoteNow,
  candidates,
  totalVotes,
  isDeadHeat,
  myVote,
  ticker,
  lastMove,
  syncRate,
  syncVotesCast,
  onCastVote,
}: VoteLeaderboardProps) {
  const accentBg = turn === 'CHAMPION' ? 'bg-slate-100/20' : 'bg-slate-400/20';
  const accentBorder = turn === 'CHAMPION' ? 'border-slate-100/80' : 'border-slate-400/80';
  const accentText = turn === 'CHAMPION' ? 'text-slate-50' : 'text-slate-200';

  return (
    <section className="bg-surface border border-borderline rounded-xl p-2 sm:p-3.5 flex flex-col gap-1.5 sm:gap-2.5">
      {/* Compact Header with inline Last move */}
      <div className="flex items-center justify-between gap-2 px-0.5">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="font-mono text-[11px] sm:text-xs text-slate-400">
            Votes <strong className="text-slate-100">{totalVotes}</strong>
          </span>
          {isDeadHeat && (
            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-full bg-urgent/20 border border-urgent text-[9px] font-mono font-bold text-urgent animate-pulse-urgent">
              <Flame className="w-2.5 h-2.5" />
              TIE
            </span>
          )}
          {syncVotesCast > 0 && (
            <span className="hidden sm:inline font-mono text-[11px] text-slate-500">
              · {syncRate}% sync
            </span>
          )}
        </div>

        {lastMove && (
          <div className="flex items-center gap-1 text-[11px] min-w-0 shrink-0">
            <span className="text-slate-500">Last:</span>
            <span className="font-mono font-bold text-slate-100">
              {lastMove.san}
              {lastMove.is_blunder ? '??' : ''}
            </span>
            {lastMove.was_bot_fallback ? (
              <span className="inline-flex items-center gap-0.5 px-1 py-0.2 rounded bg-obsidian border border-borderline text-[9px] font-mono text-slate-300">
                <Bot className="w-2.5 h-2.5" />
                Bot
              </span>
            ) : (
              lastMove.top_countries.slice(0, 2).map((code) => (
                <CountryFlag key={code} code={code} className="w-3.5 h-2.5 rounded-[2px]" />
              ))
            )}
          </div>
        )}
      </div>

      {/* Compact Candidate Bars (top 3 easily visible above the fold on mobile) */}
      <div className="flex flex-col gap-1 sm:gap-1.5">
        {candidates.length === 0 ? (
          <div className="rounded-lg border border-dashed border-borderline bg-obsidian/40 px-3 py-2 text-center text-[11px] text-slate-500">
            {phase === 'COOLDOWN' ? 'Next game soon' : 'No votes yet'}
          </div>
        ) : (
          candidates.slice(0, 5).map((cand, index) => {
            const isMine = myVote === cand.uci;
            return (
              <button
                key={cand.uci}
                type="button"
                disabled={!canVoteNow || phase !== 'VOTING'}
                onClick={() => onCastVote(cand.uci)}
                className={`relative w-full h-8 sm:h-10 rounded-lg overflow-hidden border text-left transition px-2 sm:px-2.5 flex items-center justify-between gap-2 ${
                  isMine
                    ? `${accentBorder} bg-obsidian`
                    : 'border-borderline bg-obsidian/60 hover:border-slate-600 disabled:hover:border-borderline'
                } ${canVoteNow && phase === 'VOTING' ? 'cursor-pointer active:scale-[0.99]' : 'cursor-default'}`}
              >
                {/* Vote Share Fill */}
                <div
                  className={`absolute inset-y-0 left-0 transition-[width] duration-200 ${accentBg}`}
                  style={{ width: `${Math.max(4, cand.pct)}%` }}
                />

                <div className="relative z-10 flex items-center gap-1.5 min-w-0">
                  <span className="font-mono text-[10px] text-slate-500 w-3.5 shrink-0">
                    {index + 1}
                  </span>
                  <span className={`font-mono text-xs sm:text-sm font-bold ${isMine ? accentText : 'text-slate-100'}`}>
                    {cand.san}
                  </span>
                  {isMine && (
                    <span className="text-[9px] font-mono px-1 py-0 rounded bg-obsidian/80 border border-white/25 text-white">
                      YOU
                    </span>
                  )}
                </div>

                <div className="relative z-10 flex items-center gap-1.5 shrink-0">
                  <div className="flex items-center gap-0.5">
                    {cand.top_countries.slice(0, 3).map((code) => (
                      <CountryFlag key={code} code={code} className="w-3.5 h-2.5 rounded-[2px]" />
                    ))}
                  </div>
                  <span className="font-mono text-[11px] sm:text-xs text-slate-200 w-14 text-right">
                    {cand.pct.toFixed(0)}%{' '}
                    <span className="text-slate-400">({cand.count})</span>
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>

      {/* Micro-Ticker (desktop / when active) */}
      {ticker.length > 0 && (
        <div className="hidden sm:flex border-t border-borderline pt-2 flex-wrap items-center gap-1.5">
          {ticker.slice(-4).reverse().map((item, idx) => (
            <span
              key={`${item.ts_ms}-${item.san}-${idx}`}
              className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-obsidian border border-borderline text-[11px] font-mono ${
                idx === 0 ? 'text-slate-100' : 'text-slate-400'
              }`}
            >
              <CountryFlag code={item.country} className="w-3.5 h-2.5 rounded-[2px]" />
              <span>→ {item.san}</span>
            </span>
          ))}
        </div>
      )}
    </section>
  );
}
