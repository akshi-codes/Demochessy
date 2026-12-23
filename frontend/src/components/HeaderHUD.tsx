import { useState } from 'react';
import { Crown, Globe, RotateCcw, Volume2, VolumeX, Wifi, WifiOff, X, Flag } from 'lucide-react';
import type { ChampionInfo, ClientInfo, OnlineCounts, Phase, SeriesStats, Team } from '../types';
import { CountryFlag } from './CountryFlag';

interface HeaderHUDProps {
  gameId: string;
  phase: Phase;
  turn: Team;
  champion: ChampionInfo;
  series: SeriesStats;
  onlineCounts: OnlineCounts;
  you: ClientInfo | null;
  connected: boolean;
  reconnecting: boolean;
  remainingMs: number;
  turnDurationMs: number;
  muted: boolean;
  onToggleMute: () => void;
  onFlipBoard: () => void;
}

export function HeaderHUD({
  gameId,
  phase,
  turn,
  champion,
  series,
  onlineCounts,
  you,
  connected,
  reconnecting,
  remainingMs,
  turnDurationMs,
  muted,
  onToggleMute,
  onFlipBoard,
}: HeaderHUDProps) {
  const [bannerDismissed, setBannerDismissed] = useState(false);
  const [bannerExpanded, setBannerExpanded] = useState(false);

  const clampedSec = Math.max(0, remainingMs / 1000);
  const isUrgent = phase === 'VOTING' && remainingMs <= 2500 && remainingMs > 0;
  const progress = Math.max(0, Math.min(1, remainingMs / Math.max(1, turnDurationMs)));
  const radius = 14;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - progress);
  const ringColor = isUrgent ? '#EF4444' : turn === 'CHAMPION' ? '#38BDF8' : '#FB923C';
  const totalOnline = onlineCounts.CHAMPION + onlineCounts.WORLD;

  return (
    <header className="w-full max-w-6xl mx-auto flex flex-col gap-2">
      <div className="flex items-center justify-between gap-2 bg-surface border border-borderline rounded-xl px-2.5 sm:px-4 py-2">
        {/* Brand + Match ID */}
        <div className="flex items-center gap-2 min-w-0">
          <div className="flex items-center gap-1.5 shrink-0">
            <Crown className="w-4 h-4 text-champion-crown" />
            <span className="font-bold tracking-tight text-sm sm:text-base text-slate-100">
              WorldBoard
            </span>
          </div>
          <span className="hidden sm:inline font-mono text-[11px] px-1.5 py-0.5 rounded bg-obsidian border border-borderline text-slate-400">
            #{gameId}
          </span>
          <span
            className="hidden md:inline-flex items-center gap-1 text-[11px] font-mono text-slate-400 ml-1"
            title="All-time King of the Hill series"
          >
            <span className="text-champion">{series.champion_defenses}</span>
            <span>–</span>
            <span className="text-world">{series.world_wins}</span>
            <span className="text-slate-600">({series.draws}D)</span>
          </span>
        </div>

        {/* Center Matchup Pill (compact on mobile) */}
        <div className="flex items-center gap-1.5 sm:gap-2.5 min-w-0">
          <div
            className={`flex items-center gap-1.5 px-2 py-1 rounded-lg border text-xs font-semibold transition-colors ${
              turn === 'CHAMPION' && phase === 'VOTING'
                ? 'border-champion/70 bg-champion/10 text-slate-100'
                : 'border-borderline bg-obsidian/60 text-slate-300'
            }`}
          >
            <CountryFlag code={champion.code} label={champion.name} className="w-4 h-3 rounded-[2px]" />
            <span className="hidden sm:inline truncate max-w-[92px]">{champion.name}</span>
            <span className="font-mono text-[11px] text-champion">{onlineCounts.CHAMPION}</span>
            {champion.reign_wins > 0 && (
              <span className="hidden xs:inline font-mono text-[10px] text-champion-crown">
                {champion.reign_wins}W
              </span>
            )}
          </div>

          <span className="text-[10px] font-mono uppercase text-slate-500">vs</span>

          <div
            className={`flex items-center gap-1.5 px-2 py-1 rounded-lg border text-xs font-semibold transition-colors ${
              turn === 'WORLD' && phase === 'VOTING'
                ? 'border-world/70 bg-world/10 text-slate-100'
                : 'border-borderline bg-obsidian/60 text-slate-300'
            }`}
          >
            <Globe className="w-3.5 h-3.5 text-world shrink-0" />
            <span className="hidden sm:inline">World</span>
            <span className="font-mono text-[11px] text-world">{onlineCounts.WORLD}</span>
          </div>
        </div>

        {/* Right Controls: Countdown Ring + Flip + Mute */}
        <div className="flex items-center gap-1 shrink-0">
          <div
            className="relative flex items-center justify-center w-9 h-9"
            title={phase === 'VOTING' ? 'Turn timer' : 'Next match cooldown'}
          >
            <svg className="w-9 h-9 -rotate-90" viewBox="0 0 36 36" aria-hidden="true">
              <circle cx="18" cy="18" r={radius} fill="none" stroke="#1F2737" strokeWidth="3" />
              <circle
                cx="18"
                cy="18"
                r={radius}
                fill="none"
                stroke={ringColor}
                strokeWidth="3"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={dashOffset}
              />
            </svg>
            <span
              className={`absolute font-mono text-[10px] font-bold ${
                isUrgent ? 'text-urgent animate-pulse-urgent' : 'text-slate-100'
              }`}
            >
              {clampedSec.toFixed(phase === 'VOTING' && clampedSec < 10 ? 1 : 0)}
            </span>
          </div>

          <button
            type="button"
            onClick={onFlipBoard}
            aria-label="Flip board"
            className="flex items-center justify-center w-11 h-11 rounded-lg border border-transparent hover:border-borderline hover:bg-obsidian/80 text-slate-300 hover:text-slate-100 focus:outline-none focus:ring-2 focus:ring-champion/50"
          >
            <RotateCcw className="w-4 h-4" />
          </button>

          <button
            type="button"
            onClick={onToggleMute}
            aria-label={muted ? 'Unmute sounds' : 'Mute sounds'}
            className="flex items-center justify-center w-11 h-11 rounded-lg border border-transparent hover:border-borderline hover:bg-obsidian/80 text-slate-300 hover:text-slate-100 focus:outline-none focus:ring-2 focus:ring-champion/50"
          >
            {muted ? <VolumeX className="w-4 h-4 text-slate-500" /> : <Volume2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Compact Status Sub-Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1 text-[11px] sm:text-xs">
        <div className="flex items-center gap-2 min-w-0">
          {connected ? (
            <span className="inline-flex items-center gap-1 text-emerald-400 font-mono">
              <Wifi className="w-3.5 h-3.5" />
              <span className="hidden xs:inline">LIVE</span>
              <span className="text-slate-500">· {totalOnline}</span>
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-amber-400 font-mono">
              <WifiOff className="w-3.5 h-3.5" />
              {reconnecting ? 'RECONNECTING…' : 'OFFLINE'}
            </span>
          )}

          {you && (
            <span className="inline-flex items-center gap-1.5 text-slate-300 truncate">
              <span className="text-slate-500">You:</span>
              <CountryFlag code={you.country} label={you.country_name} className="w-4 h-3 rounded-[2px]" />
              <span className={you.team === 'CHAMPION' ? 'text-champion font-semibold' : 'text-world font-semibold'}>
                {you.team === 'CHAMPION' ? 'Champion (White)' : 'World (Black)'}
              </span>
              {!you.can_vote && (
                <span className="px-1.5 py-0.5 rounded bg-obsidian border border-borderline text-[10px] font-mono text-slate-400">
                  SPECTATOR
                </span>
              )}
            </span>
          )}
        </div>

        {/* Dismissible Coming Soon Banner */}
        {!bannerDismissed && (
          <div className="flex items-center gap-1.5 bg-surface/90 border border-borderline rounded-full pl-2.5 pr-1 py-0.5 max-w-full">
            <button
              type="button"
              onClick={() => setBannerExpanded((v) => !v)}
              className="inline-flex items-center gap-1.5 text-[11px] text-slate-300 hover:text-white focus:outline-none truncate"
            >
              <Flag className="w-3 h-3 text-champion-crown shrink-0" />
              <span className="truncate">
                <strong className="text-slate-100">1v1 Country Derbies</strong> — Coming Soon
              </span>
            </button>
            <button
              type="button"
              onClick={() => setBannerDismissed(true)}
              aria-label="Dismiss coming soon banner"
              className="flex items-center justify-center w-6 h-6 rounded-full text-slate-500 hover:text-slate-200 hover:bg-obsidian/80 shrink-0"
            >
              <X className="w-3 h-3" />
            </button>
          </div>
        )}
      </div>

      {!bannerDismissed && bannerExpanded && (
        <div className="bg-surface border border-borderline rounded-lg px-3 py-2 text-xs text-slate-300 flex items-center justify-between gap-3">
          <span>
            Once live traffic scales up, WorldBoard will unlock direct head-to-head country showdowns alongside King of the Hill.
          </span>
          <button
            type="button"
            onClick={() => setBannerExpanded(false)}
            className="text-champion hover:underline shrink-0 font-medium"
          >
            Got it
          </button>
        </div>
      )}
    </header>
  );
}
