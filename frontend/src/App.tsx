import { useEffect, useRef, useState } from 'react';
import { ComingSoonCard } from './components/ComingSoonCard';
import { DevChaosToolbar } from './components/DevChaosToolbar';
import { EvalBar } from './components/EvalBar';
import { HeaderHUD } from './components/HeaderHUD';
import { LeaderboardModal } from './components/LeaderboardModal';
import { LiveBoard } from './components/LiveBoard';
import { MatchReceiptModal } from './components/MatchReceiptModal';
import { MoveStrip } from './components/MoveStrip';
import { PromotionPollBar } from './components/PromotionPollBar';
import { SupportStrip } from './components/SupportStrip';
import { VoteLeaderboard } from './components/VoteLeaderboard';
import { useWorldBoardWS } from './hooks/useWorldBoardWS';
import { soundEngine } from './utils/sounds';

export default function App() {
  const { state, countryOverride, castVote, castPromoVote, toggleDevSim, switchCountryOverride } = useWorldBoardWS();
  const [manualFlip, setManualFlip] = useState(false);
  const [leaderboardOpen, setLeaderboardOpen] = useState(false);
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
    <div className="min-h-[100dvh] w-full bg-obsidian text-slate-100 safe-area-pad flex flex-col gap-2 sm:gap-3">
      <HeaderHUD
        gameId={state.gameId}
        phase={state.phase}
        turn={state.turn}
        champion={state.champion}
        onlineCounts={state.onlineCounts}
        you={state.you}
        connected={state.connected}
        reconnecting={state.reconnecting}
        muted={muted}
        onToggleMute={handleToggleMute}
        onFlipBoard={() => setManualFlip((v) => !v)}
        onOpenLeaderboard={() => setLeaderboardOpen(true)}
      />

      {/* Mobile-first stacked layout -> Laptop 2-column broadcast view */}
      <main className="w-full max-w-6xl mx-auto flex-1 grid grid-cols-1 lg:grid-cols-[minmax(0,640px)_minmax(300px,1fr)] gap-2 lg:gap-6 items-start">
        <section className="flex flex-col lg:flex-row gap-1.5 lg:gap-3 items-stretch w-full">
          <div className="order-2 lg:order-1 w-full lg:w-auto flex">
            <EvalBar
              evalScore={state.evalScore}
              orientation={orientation}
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
              connectionNotice={!state.connected ? state.connectionNotice : null}
              onCastVote={castVote}
            />
          </div>
        </section>

        <aside className="flex flex-col gap-2 w-full">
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

          <MoveStrip moves={state.moveHistory} />
        </aside>
      </main>

      <footer className="w-full max-w-6xl mx-auto pt-0.5">
        <SupportStrip country={state.you?.country ?? null} compact />
      </footer>

      <DevChaosToolbar
        currentCountry={countryOverride}
        activeCountry={state.you?.country ?? null}
        devSimEnabled={state.devSimEnabled}
        onSelectCountry={switchCountryOverride}
        onToggleSim={toggleDevSim}
      />

      {state.phase === 'VOTING' && !leaderboardOpen && <ComingSoonCard />}

      {leaderboardOpen && (
        <LeaderboardModal
          entries={state.leaderboard}
          champion={state.champion}
          onClose={() => setLeaderboardOpen(false)}
        />
      )}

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
