import { useEffect, useRef, useState } from 'react';
import { Crown, Globe, Trophy } from 'lucide-react';
import { CountryFlag } from './components/CountryFlag';
import { DevChaosToolbar } from './components/DevChaosToolbar';
import { EvalBar } from './components/EvalBar';
import { HeaderHUD } from './components/HeaderHUD';
import { LiveBoard } from './components/LiveBoard';
import { VoteLeaderboard } from './components/VoteLeaderboard';
import { useWorldBoardWS } from './hooks/useWorldBoardWS';
import { formatTermination } from './utils/evalFormat';
import { soundEngine } from './utils/sounds';

export default function App() {
  const { state, countryOverride, castVote, toggleDevSim, switchCountryOverride } = useWorldBoardWS();
  const [manualFlip, setManualFlip] = useState(false);
  const [muted, setMuted] = useState(() => soundEngine.isMuted());
  const [nowMs, setNowMs] = useState(() => Date.now());
  const lastTickSecRef = useRef<number | null>(null);

  useEffect(() => {
    const id = window.setInterval(() => {
      setNowMs(Date.now());
    }, 60);
    return () => window.clearInterval(id);
  }, []);

  const serverNowEstimate = nowMs + state.clockOffsetMs;
  const remainingMs = Math.max(0, state.turnEndsAtMs - serverNowEstimate);

  // Subtle countdown tick during final 3 seconds.
  useEffect(() => {
    if (state.phase !== 'VOTING' || !state.connected) {
      lastTickSecRef.current = null;
      return;
    }
    const sec = Math.ceil(remainingMs / 1000);
    if (sec >= 1 && sec <= 3 && lastTickSecRef.current !== sec) {
      lastTickSecRef.current = sec;
      soundEngine.playTick(sec === 1);
    } else if (sec > 3) {
      lastTickSecRef.current = null;
    }
  }, [remainingMs, state.phase, state.connected]);

  const baseOrientation: 'white' | 'black' = state.you?.team === 'WORLD' ? 'black' : 'white';
  const orientation: 'white' | 'black' = manualFlip
    ? baseOrientation === 'white'
      ? 'black'
      : 'white'
    : baseOrientation;

  const canVoteNow =
    state.connected &&
    state.phase === 'VOTING' &&
    Boolean(state.you?.can_vote) &&
    state.you?.team === state.turn;

  const handleToggleMute = () => {
    setMuted(soundEngine.toggleMute());
  };

  return (
    <div className="min-h-[100dvh] w-full bg-obsidian text-slate-100 safe-area-pad flex flex-col gap-3">
      <HeaderHUD
        gameId={state.gameId}
        phase={state.phase}
        turn={state.turn}
        champion={state.champion}
        series={state.series}
        onlineCounts={state.onlineCounts}
        you={state.you}
        connected={state.connected}
        reconnecting={state.reconnecting}
        remainingMs={remainingMs}
        turnDurationMs={state.turnDurationMs}
        muted={muted}
        onToggleMute={handleToggleMute}
        onFlipBoard={() => setManualFlip((v) => !v)}
      />

      {/* Mobile-first stacked layout -> Laptop 2-column broadcast view */}
      <main className="w-full max-w-6xl mx-auto flex-1 grid grid-cols-1 lg:grid-cols-[minmax(0,640px)_minmax(300px,1fr)] gap-3 lg:gap-6 items-start">
        <section className="flex flex-col lg:flex-row gap-2.5 lg:gap-3 items-stretch w-full">
          <div className="order-2 lg:order-1 w-full lg:w-auto flex">
            <EvalBar
              evalScore={state.evalScore}
              orientation={orientation}
              blunderAlert={state.blunderAlert}
            />
          </div>

          <div className="order-1 lg:order-2 flex-1 min-w-0">
            <LiveBoard
              fen={state.fen}
              ply={state.ply}
              phase={state.phase}
              turn={state.turn}
              canVoteNow={canVoteNow}
              orientation={orientation}
              candidates={state.candidates}
              myVote={state.myVote}
              lastMove={state.lastMove}
              flashArrow={state.flashArrow}
              inCheck={state.inCheck}
              remainingMs={remainingMs}
              turnDurationMs={state.turnDurationMs}
              onCastVote={castVote}
            />
          </div>
        </section>

        <aside className="flex flex-col gap-3 w-full">
          <VoteLeaderboard
            phase={state.phase}
            turn={state.turn}
            canVoteNow={canVoteNow}
            candidates={state.candidates}
            totalVotes={state.totalVotes}
            isDeadHeat={state.isDeadHeat}
            myVote={state.myVote}
            ticker={state.ticker}
            lastMove={state.lastMove}
            syncRate={state.syncRate}
            syncVotesCast={state.syncVotesCast}
            onCastVote={castVote}
          />

          {/* Compact Cooldown Result Card (upgraded to full viral PNG receipt in Phase 4) */}
          {state.phase === 'COOLDOWN' && state.receipt && (
            <section className="bg-surface border border-champion-crown/60 rounded-xl p-4 flex flex-col gap-2 shadow-xl">
              <div className="flex items-center justify-between gap-2 text-xs font-mono text-champion-crown">
                <span className="inline-flex items-center gap-1.5">
                  <Trophy className="w-4 h-4" />
                  MATCH #{state.receipt.game_id}
                </span>
                <span>Next in {Math.max(0, Math.ceil(remainingMs / 1000))}s</span>
              </div>
              <div className="text-base font-bold text-slate-100">
                {state.receipt.winner === 'DRAW'
                  ? `Draw — ${formatTermination(state.receipt.termination)}`
                  : state.receipt.next_champion.crowned
                    ? `${state.receipt.next_champion.name} dethroned ${state.receipt.previous_champion.name}`
                    : `${state.receipt.next_champion.name} defends the crown`}
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-300">
                <Crown className="w-3.5 h-3.5 text-champion-crown shrink-0" />
                <span>Champion:</span>
                <CountryFlag code={state.receipt.next_champion.code} className="w-4 h-3 rounded-[2px]" />
                <span className="font-semibold">{state.receipt.next_champion.name}</span>
                {state.receipt.mvp_country && (
                  <span className="ml-auto font-mono text-slate-400">
                    MVP {state.receipt.mvp_country.share_pct}%
                  </span>
                )}
              </div>
            </section>
          )}

          {/* Recent Move History Strip */}
          {state.moveHistory.length > 0 && (
            <section className="bg-surface border border-borderline rounded-xl p-3 flex flex-col gap-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-300">Move Feed</span>
                <span className="font-mono text-slate-500 inline-flex items-center gap-1">
                  <Globe className="w-3 h-3" />
                  {state.moveHistory.length} plies
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto">
                {state.moveHistory.slice(-16).map((mv) => (
                  <span
                    key={mv.ply}
                    className={`font-mono text-[11px] px-1.5 py-0.5 rounded border ${
                      mv.is_blunder
                        ? 'border-urgent/60 bg-urgent/15 text-red-200'
                        : mv.team === 'CHAMPION'
                          ? 'border-borderline bg-obsidian text-champion'
                          : 'border-borderline bg-obsidian text-world'
                    }`}
                  >
                    {mv.ply % 2 === 1 ? `${Math.ceil(mv.ply / 2)}. ` : ''}
                    {mv.san}
                    {mv.is_blunder ? '??' : ''}
                  </span>
                ))}
              </div>
            </section>
          )}
        </aside>
      </main>

      <DevChaosToolbar
        currentCountry={countryOverride}
        activeCountry={state.you?.country ?? null}
        devSimEnabled={state.devSimEnabled}
        onSelectCountry={switchCountryOverride}
        onToggleSim={toggleDevSim}
      />
    </div>
  );
}
