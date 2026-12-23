import { useEffect, useRef, useState } from 'react';
import { DevChaosToolbar } from './components/DevChaosToolbar';
import { EvalBar } from './components/EvalBar';
import { HeaderHUD } from './components/HeaderHUD';
import { LiveBoard } from './components/LiveBoard';
import { MatchReceiptModal } from './components/MatchReceiptModal';
import { PromotionPollBar } from './components/PromotionPollBar';
import { SupportStrip } from './components/SupportStrip';
import { VoteLeaderboard } from './components/VoteLeaderboard';
import { useWorldBoardWS } from './hooks/useWorldBoardWS';
import { soundEngine } from './utils/sounds';

export default function App() {
  const { state, countryOverride, castVote, castPromoVote, toggleDevSim, switchCountryOverride } = useWorldBoardWS();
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
              defaultPromotion={state.defaultPromotion}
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
          {state.phase === 'VOTING' && state.promotionPoll && (
            <PromotionPollBar
              poll={state.promotionPoll}
              canVote={
                state.connected &&
                Boolean(state.you?.can_vote) &&
                state.you?.team === state.promotionPoll.team
              }
              myVote={state.myPromoVote}
              onVote={castPromoVote}
            />
          )}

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

          {/* Recent Moves Strip */}
          {state.moveHistory.length > 0 && (
            <section className="flex flex-wrap gap-1.5 px-1 max-h-20 overflow-y-auto">
              {state.moveHistory.slice(-18).map((mv) => (
                <span
                  key={mv.ply}
                  className={`font-mono text-[11px] px-1.5 py-0.5 rounded border ${
                    mv.is_blunder
                      ? 'border-urgent/60 bg-urgent/15 text-red-200'
                      : mv.team === 'CHAMPION'
                        ? 'border-borderline bg-surface text-champion'
                        : 'border-borderline bg-surface text-world'
                  }`}
                >
                  {mv.ply % 2 === 1 ? `${Math.ceil(mv.ply / 2)}. ` : ''}
                  {mv.san}
                  {mv.is_blunder ? '??' : ''}
                </span>
              ))}
            </section>
          )}
        </aside>
      </main>

      <footer className="w-full max-w-6xl mx-auto pt-1">
        <SupportStrip country={state.you?.country ?? null} compact />
      </footer>

      <DevChaosToolbar
        currentCountry={countryOverride}
        activeCountry={state.you?.country ?? null}
        devSimEnabled={state.devSimEnabled}
        onSelectCountry={switchCountryOverride}
        onToggleSim={toggleDevSim}
      />

      {state.phase === 'COOLDOWN' && state.receipt && (
        <MatchReceiptModal
          receipt={state.receipt}
          remainingMs={remainingMs}
          cooldownDurationMs={state.turnDurationMs}
          syncRate={state.syncRate}
          syncVotesCast={state.syncVotesCast}
          userCountry={state.you?.country ?? null}
        />
      )}
    </div>
  );
}
