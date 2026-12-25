import { useEffect } from 'react';
import { X } from 'lucide-react';
import type { ChampionInfo, LeaderboardEntry } from '../types';
import { CountryFlag } from './CountryFlag';

interface LeaderboardModalProps {
  entries: LeaderboardEntry[];
  champion: ChampionInfo;
  onClose: () => void;
}

function PodiumStep({
  entry,
  rank,
  heightClass,
  surfaceClass,
}: {
  entry: LeaderboardEntry | undefined;
  rank: 1 | 2 | 3;
  heightClass: string;
  surfaceClass: string;
}) {
  return (
    <div className="flex-1 flex flex-col items-center justify-end gap-2 min-w-0">
      {entry ? (
        <div className="flex flex-col items-center gap-1 min-w-0 w-full px-1">
          <CountryFlag
            code={entry.code}
            label={entry.name}
            className="w-7 h-5 rounded-[3px] shadow-md"
          />
          <span className="text-xs font-semibold text-slate-100 truncate max-w-full">
            {entry.name}
          </span>
          <span className="font-mono text-[11px] text-slate-400">
            {entry.wins} {entry.wins === 1 ? 'win' : 'wins'}
          </span>
        </div>
      ) : (
        <span className="text-[11px] font-mono text-slate-600 pb-3">—</span>
      )}

      <div
        className={`w-full rounded-t-xl border border-b-0 flex items-start justify-center pt-2.5 font-mono font-bold ${heightClass} ${surfaceClass}`}
      >
        <span className={rank === 1 ? 'text-slate-950 text-base' : 'text-slate-200 text-sm'}>
          {rank}
        </span>
      </div>
    </div>
  );
}

export function LeaderboardModal({ entries, champion, onClose }: LeaderboardModalProps) {
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [onClose]);

  const first = entries[0];
  const second = entries[1];
  const third = entries[2];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Top 3 countries leaderboard"
      onClick={onClose}
      className="fixed inset-0 z-50 bg-obsidian/75 backdrop-blur-sm flex items-center justify-center p-3"
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-sm bg-surface border border-borderline rounded-2xl shadow-2xl overflow-hidden flex flex-col"
      >
        <div className="flex items-center justify-between px-4 py-3 border-b border-borderline">
          <h2 className="font-display font-bold text-base text-slate-50">Top countries</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close leaderboard"
            className="flex items-center justify-center w-8 h-8 rounded-full text-slate-400 hover:text-white hover:bg-obsidian/80 transition"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="px-4 pt-5 pb-0">
          {entries.length === 0 ? (
            <div className="py-10 text-center text-xs font-mono text-slate-500">
              No finished games yet
            </div>
          ) : (
            <div className="flex items-end gap-2 min-h-[190px]">
              <PodiumStep
                entry={second}
                rank={2}
                heightClass="h-[72px]"
                surfaceClass="bg-zinc-800 border-zinc-600"
              />
              <PodiumStep
                entry={first}
                rank={1}
                heightClass="h-[104px]"
                surfaceClass="bg-slate-100 border-slate-200"
              />
              <PodiumStep
                entry={third}
                rank={3}
                heightClass="h-[52px]"
                surfaceClass="bg-zinc-900 border-zinc-700"
              />
            </div>
          )}
        </div>

        <div className="px-4 py-2.5 border-t border-borderline bg-obsidian/60 flex items-center justify-between text-[11px]">
          <div className="flex items-center gap-1.5 text-slate-300 min-w-0">
            <span className="text-slate-500">Now:</span>
            <CountryFlag code={champion.code} label={champion.name} className="w-4 h-3 rounded-[2px]" />
            <span className="font-semibold truncate">{champion.name}</span>
          </div>
          <span className="font-mono text-slate-400 shrink-0">
            {champion.reign_wins}W · Best {champion.best_reign}W
          </span>
        </div>
      </div>
    </div>
  );
}
