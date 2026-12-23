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
  const accentBg = turn === 'CHAMPION' ? 'bg-champion/25' : 'bg-world/25';
  const accentBorder = turn === 'CHAMPION' ? 'border-champion/70' : 'border-world/70';
  const accentText = turn === 'CHAMPION' ? 'text-champion' : 'text-world';

  return (
    <section className="bg-surface border border-borderline rounded-xl p-3 sm:p-4 flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-bold tracking-tight text-slate-100">Live Votes</h2>
          <span className="font-mono text-xs px-1.5 py-0.5 rounded bg-obsidian border border-borderline text-slate-300">
            {totalVotes}
          </span>
          {isDeadHeat && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-urgent/20 border border-urgent text-[10px] font-mono font-bold text-urgent animate-pulse-urgent">
              <Flame className="w-3 h-3" />
              DEAD HEAT
            </span>
          )}
        </div>
        {syncVotesCast > 0 && (
          <span className="font-mono text-[11px] text-slate-400">
            Sync <strong className="text-slate-100">{syncRate}%</strong>
          </span>
        )}
      </div>

      {/* Candidate List */}
      <div className="flex flex-col gap-1.5">
        {candidates.length === 0 ? (
          <div className="rounded-lg border border-dashed border-borderline bg-obsidian/40 px-3 py-4 text-center text-xs text-slate-400">
            {phase === 'COOLDOWN'
              ? 'Next round starting shortly…'
              : 'No votes yet this turn. First vote takes the lead (0 votes → Auto-Pilot).'}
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
                className={`relative w-full min-h-[44px] rounded-lg overflow-hidden border text-left transition px-2.5 py-1.5 flex items-center justify-between gap-2 ${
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

                <div className="relative z-10 flex items-center gap-2 min-w-0">
                  <span className="font-mono text-[11px] text-slate-500 w-4 shrink-0">#{index + 1}</span>
                  <span className={`font-mono text-sm font-bold ${isMine ? accentText : 'text-slate-100'}`}>
                    {cand.san}
                  </span>
                  {isMine && (
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-obsidian/80 border border-white/25 text-white">
                      YOU
                    </span>
                  )}
                </div>

                <div className="relative z-10 flex items-center gap-2 shrink-0">
                  <div className="flex items-center gap-1">
                    {cand.top_countries.slice(0, 3).map((code) => (
                      <CountryFlag key={code} code={code} className="w-4 h-3 rounded-[2px]" />
                    ))}
                  </div>
                  <span className="font-mono text-xs text-slate-200 w-16 text-right">
                    {cand.pct.toFixed(0)}%{' '}
                    <span className="text-slate-400">({cand.count})</span>
                  </span>
                </div>
              </button>
            );
          })
        )}
      </div>

      {/* Last Executed Move Badge */}
      {lastMove && (
        <div className="flex items-center justify-between gap-2 border-t border-borderline pt-2.5 text-xs">
          <div className="flex items-center gap-1.5 text-slate-400 min-w-0">
            <span>Last:</span>
            <span className="font-mono font-bold text-slate-100">
              {lastMove.san}
              {lastMove.is_blunder ? '??' : ''}
            </span>
            {lastMove.was_bot_fallback ? (
              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-obsidian border border-borderline text-[10px] font-mono text-amber-300">
                <Bot className="w-3 h-3" />
                Auto-Pilot
              </span>
            ) : (
              <span className="font-mono text-[11px] text-slate-400">({lastMove.vote_count}v)</span>
            )}
          </div>
          {!lastMove.was_bot_fallback && lastMove.top_countries.length > 0 && (
            <div className="flex items-center gap-1 shrink-0">
              {lastMove.top_countries.slice(0, 3).map((code) => (
                <CountryFlag key={code} code={code} className="w-4 h-3 rounded-[2px]" />
              ))}
            </div>
          )}
        </div>
      )}

      {/* Live Micro-Ticker */}
      {ticker.length > 0 && (
        <div className="border-t border-borderline pt-2 flex flex-wrap items-center gap-1.5">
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
