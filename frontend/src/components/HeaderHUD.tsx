import { ArrowUpDown, Users, Volume2, VolumeX, Wifi, WifiOff } from 'lucide-react';
import type { ChampionInfo, ClientInfo, OnlineCounts, Phase, Team } from '../types';
import { formatGameLabel } from '../utils/evalFormat';
import { BrandWordmark } from './BrandWordmark';
import { CountryFlag } from './CountryFlag';
import { EarthIcon } from './EarthIcon';

interface HeaderHUDProps {
  gameId: string;
  phase: Phase;
  turn: Team;
  champion: ChampionInfo;
  onlineCounts: OnlineCounts;
  you: ClientInfo | null;
  connected: boolean;
  reconnecting: boolean;
  muted: boolean;
  onToggleMute: () => void;
  onFlipBoard: () => void;
  onOpenLeaderboard: () => void;
}

function PodiumIcon({ className = 'w-4 h-4' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      <path d="M3 20h18" />
      <rect x="3" y="13" width="6" height="7" rx="1" />
      <rect x="9" y="6" width="6" height="14" rx="1" />
      <rect x="15" y="15" width="6" height="5" rx="1" />
    </svg>
  );
}

export function HeaderHUD({
  gameId,
  phase,
  turn,
  champion,
  onlineCounts,
  you,
  connected,
  reconnecting,
  muted,
  onToggleMute,
  onFlipBoard,
  onOpenLeaderboard,
}: HeaderHUDProps) {
  return (
    <header className="w-full max-w-6xl mx-auto flex flex-col gap-1">
      <div className="flex items-center justify-between gap-1 sm:gap-2 bg-surface border border-borderline rounded-xl px-2 sm:px-4 py-1">
        {/* Animated text wordmark: Democracy -> Demochessy */}
        <div className="flex items-baseline gap-2 min-w-0 shrink-0">
          <BrandWordmark className="text-[15px] xs:text-[17px] sm:text-xl" />
          <span className="hidden sm:inline font-mono text-[11px] text-slate-500">
            {formatGameLabel(gameId)}
          </span>
        </div>

        {/* Matchup counts */}
        <div className="flex items-center gap-1 sm:gap-2 min-w-0">
          <div
            className={`flex items-center gap-1 sm:gap-1.5 px-1.5 sm:px-2 py-1 rounded-lg border text-xs font-semibold transition-colors ${
              turn === 'CHAMPION' && phase === 'VOTING'
                ? 'border-slate-100/80 bg-slate-100/10 text-slate-50'
                : 'border-borderline bg-obsidian/60 text-slate-300'
            }`}
          >
            <CountryFlag code={champion.code} label={champion.name} className="w-4 h-3 rounded-[2px]" />
            <span className="hidden sm:inline truncate max-w-[92px]">{champion.name}</span>
            <span
              className="inline-flex items-center gap-0.5 font-mono text-[11px] text-champion"
              title="Players online"
              aria-label={`${onlineCounts.CHAMPION} players online`}
            >
              <Users className="w-3 h-3 opacity-70" aria-hidden="true" />
              {onlineCounts.CHAMPION}
            </span>
            {champion.reign_wins > 0 && (
              <span className="hidden sm:inline font-mono text-[10px] text-champion-crown">
                {champion.reign_wins}W
              </span>
            )}
          </div>

          <span className="text-[10px] font-mono text-slate-600">vs</span>

          <div
            className={`flex items-center gap-1 sm:gap-1.5 px-1.5 sm:px-2 py-1 rounded-lg border text-xs font-semibold transition-colors ${
              turn === 'WORLD' && phase === 'VOTING'
                ? 'border-slate-500 bg-obsidian text-slate-100'
                : 'border-borderline bg-obsidian/60 text-slate-300'
            }`}
          >
            <EarthIcon className="w-3.5 h-3.5 shrink-0" />
            <span className="hidden sm:inline">World</span>
            <span
              className="inline-flex items-center gap-0.5 font-mono text-[11px] text-world"
              title="Players online"
              aria-label={`${onlineCounts.WORLD} players online`}
            >
              <Users className="w-3 h-3 opacity-70" aria-hidden="true" />
              {onlineCounts.WORLD}
            </span>
          </div>
        </div>

        {/* 3 Compact Right Controls: Podium + Flip + Sound */}
        <div className="flex items-center gap-0 sm:gap-0.5 shrink-0">
          <button
            type="button"
            onClick={onOpenLeaderboard}
            aria-label="Top countries leaderboard"
            className="flex items-center justify-center w-8 h-9 sm:w-10 sm:h-10 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-obsidian/70 focus:outline-none focus:ring-2 focus:ring-champion/50"
          >
            <PodiumIcon className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={onFlipBoard}
            aria-label="Flip board"
            className="flex items-center justify-center w-8 h-9 sm:w-10 sm:h-10 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-obsidian/70 focus:outline-none focus:ring-2 focus:ring-champion/50"
          >
            <ArrowUpDown className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={onToggleMute}
            aria-label={muted ? 'Unmute sounds' : 'Mute sounds'}
            className="flex items-center justify-center w-8 h-9 sm:w-10 sm:h-10 rounded-lg text-slate-400 hover:text-slate-100 hover:bg-obsidian/70 focus:outline-none focus:ring-2 focus:ring-champion/50"
          >
            {muted ? <VolumeX className="w-4 h-4 text-slate-600" /> : <Volume2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Minimal status line */}
      <div className="flex items-center justify-between gap-2 px-1 text-[11px]">
        <div className="flex items-center gap-2 min-w-0">
          {connected ? (
            <span className="inline-flex items-center gap-1 text-emerald-400 font-mono">
              <Wifi className="w-3 h-3" />
              <span className="hidden xs:inline">live</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-slate-400 font-mono truncate">
              <WifiOff className="w-3 h-3 shrink-0" />
              <span>{reconnecting ? 'reconnecting' : 'offline'}</span>
            </span>
          )}

          {you && (
            <span className="inline-flex items-center gap-1.5 text-slate-300 truncate">
              <CountryFlag code={you.country} label={you.country_name} className="w-4 h-3 rounded-[2px]" />
              <span className={you.team === 'CHAMPION' ? 'text-champion font-medium' : 'text-world font-medium'}>
                {you.team === 'CHAMPION' ? 'White' : 'Black'}
              </span>
              {!you.can_vote && (
                <span className="font-mono text-[10px] text-slate-500">watching</span>
              )}
            </span>
          )}
        </div>

        <span className="sm:hidden font-mono text-[10px] text-slate-500">
          {formatGameLabel(gameId)}
        </span>
      </div>
    </header>
  );
}
