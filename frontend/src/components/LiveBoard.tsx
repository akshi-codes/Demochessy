import { useEffect, useMemo, useState } from 'react';
import { Chess, type Square } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { CandidateMove, FlashArrow, MoveRecord, Phase, Team } from '../types';
import {
  BOARD_SVG_SIZE,
  arrowOpacity,
  arrowStrokeWidth,
  shortenArrow,
  squareToCenter,
} from '../utils/boardCoords';

interface PendingPromotion {
  from: string;
  to: string;
}

interface LiveBoardProps {
  fen: string;
  ply: number;
  phase: Phase;
  turn: Team;
  canVoteNow: boolean;
  orientation: 'white' | 'black';
  candidates: CandidateMove[];
  myVote: string | null;
  lastMove: MoveRecord | null;
  flashArrow: FlashArrow | null;
  inCheck: boolean;
  remainingMs: number;
  turnDurationMs: number;
  onCastVote: (uci: string) => void;
}

const PROMO_PIECES = [
  { code: 'q', label: 'Queen', glyph: 'Q' },
  { code: 'r', label: 'Rook', glyph: 'R' },
  { code: 'b', label: 'Bishop', glyph: 'B' },
  { code: 'n', label: 'Knight', glyph: 'N' },
] as const;

export function LiveBoard({
  fen,
  ply,
  phase,
  turn,
  canVoteNow,
  orientation,
  candidates,
  myVote,
  lastMove,
  flashArrow,
  inCheck,
  remainingMs,
  turnDurationMs,
  onCastVote,
}: LiveBoardProps) {
  const [selectedSquare, setSelectedSquare] = useState<Square | null>(null);
  const [pendingPromotion, setPendingPromotion] = useState<PendingPromotion | null>(null);

  const game = useMemo(() => {
    const instance = new Chess();
    try {
      instance.load(fen);
    } catch {
      // Keep start position if transient FEN invalid.
    }
    return instance;
  }, [fen]);

  // Clear local selection & promotion prompt whenever the turn rolls over.
  useEffect(() => {
    setSelectedSquare(null);
    setPendingPromotion(null);
  }, [ply, phase]);

  const flipped = orientation === 'black';
  const progressPct = Math.max(0, Math.min(100, (remainingMs / Math.max(1, turnDurationMs)) * 100));
  const isUrgent = phase === 'VOTING' && remainingMs <= 2500 && remainingMs > 0;
  const barColor = isUrgent ? 'bg-urgent animate-pulse-urgent' : turn === 'CHAMPION' ? 'bg-champion' : 'bg-world';

  const legalMovesForSelected = useMemo(() => {
    if (!selectedSquare || !canVoteNow) return [];
    return game.moves({ square: selectedSquare, verbose: true });
  }, [game, selectedSquare, canVoteNow]);

  const kingInCheckSquare = useMemo(() => {
    if (!inCheck && !game.inCheck()) return null;
    const activeColor = game.turn();
    const board = game.board();
    for (let r = 0; r < 8; r += 1) {
      for (let c = 0; c < 8; c += 1) {
        const piece = board[r][c];
        if (piece && piece.type === 'k' && piece.color === activeColor) {
          return `${String.fromCharCode(97 + c)}${8 - r}`;
        }
      }
    }
    return null;
  }, [game, inCheck]);

  const attemptMove = (from: string, to: string, promotion?: string): boolean => {
    if (!canVoteNow || phase !== 'VOTING') return false;
    const matches = game
      .moves({ square: from as Square, verbose: true })
      .filter((m) => m.to === to);
    if (matches.length === 0) return false;

    const isPromotion = matches.some((m) => m.promotion);
    if (isPromotion && !promotion) {
      // Auto-select Queen in the picker default while offering instant Q/R/B/N choice.
      setPendingPromotion({ from, to });
      setSelectedSquare(null);
      return false;
    }

    const promoSuffix = isPromotion ? (promotion ?? 'q') : '';
    onCastVote(`${from}${to}${promoSuffix}`);
    setSelectedSquare(null);
    setPendingPromotion(null);
    return true;
  };

  const handlePieceDrop = (sourceSquare: Square, targetSquare: Square): boolean => {
    if (!canVoteNow) return false;
    attemptMove(sourceSquare, targetSquare);
    // Keep server-authoritative board position unchanged until timer resolves.
    return false;
  };

  const handleSquareClick = (square: Square) => {
    if (!canVoteNow || phase !== 'VOTING') {
      setSelectedSquare(null);
      return;
    }
    if (selectedSquare === square) {
      setSelectedSquare(null);
      return;
    }
    if (selectedSquare) {
      const moved = attemptMove(selectedSquare, square);
      if (moved) return;
      const piece = game.get(square);
      if (piece && piece.color === game.turn()) {
        setSelectedSquare(square);
        return;
      }
      setSelectedSquare(null);
      return;
    }
    const piece = game.get(square);
    if (piece && piece.color === game.turn()) {
      setSelectedSquare(square);
    }
  };

  const customSquareStyles = useMemo(() => {
    const styles: Record<string, Record<string, string>> = {};

    if (lastMove && lastMove.uci.length >= 4) {
      const fromSq = lastMove.uci.slice(0, 2);
      const toSq = lastMove.uci.slice(2, 4);
      styles[fromSq] = { backgroundColor: 'rgba(251, 191, 36, 0.22)' };
      styles[toSq] = { backgroundColor: 'rgba(251, 191, 36, 0.30)' };
    }

    if (kingInCheckSquare) {
      styles[kingInCheckSquare] = {
        background: 'radial-gradient(circle, rgba(239,68,68,0.85) 0%, rgba(239,68,68,0.28) 65%, transparent 72%)',
      };
    }

    if (selectedSquare) {
      styles[selectedSquare] = {
        ...styles[selectedSquare],
        backgroundColor: turn === 'CHAMPION' ? 'rgba(56, 189, 248, 0.38)' : 'rgba(251, 146, 60, 0.38)',
      };
    }

    for (const mv of legalMovesForSelected) {
      const isCapture = Boolean(mv.captured);
      styles[mv.to] = {
        ...styles[mv.to],
        background: isCapture
          ? 'radial-gradient(circle, transparent 58%, rgba(255,255,255,0.45) 62%, transparent 72%)'
          : 'radial-gradient(circle, rgba(255,255,255,0.42) 20%, transparent 24%)',
      };
    }

    return styles;
  }, [lastMove, kingInCheckSquare, selectedSquare, legalMovesForSelected, turn]);

  const activeColorHex = turn === 'CHAMPION' ? '#38BDF8' : '#FB923C';

  // Build arrows from top-5 candidates, plus ensure user's own vote is visible even if outside top 5.
  const arrowEntries = useMemo(() => {
    const list = candidates.slice(0, 5).map((cand, idx) => ({
      uci: cand.uci,
      pct: cand.pct,
      isLeader: idx === 0,
      isMine: myVote === cand.uci,
      color: activeColorHex,
    }));

    if (myVote && myVote.length >= 4 && !list.some((item) => item.uci === myVote)) {
      list.push({
        uci: myVote,
        pct: 8,
        isLeader: false,
        isMine: true,
        color: '#E2E8F0',
      });
    }
    return list;
  }, [candidates, myVote, activeColorHex]);

  const renderArrow = (
    uci: string,
    color: string,
    strokeWidth: number,
    opacity: number,
    key: string,
    opts?: { isLeader?: boolean; isMine?: boolean; isFlash?: boolean },
  ) => {
    const fromSq = uci.slice(0, 2);
    const toSq = uci.slice(2, 4);
    if (fromSq.length !== 2 || toSq.length !== 2) return null;

    const fromCenter = squareToCenter(fromSq, flipped);
    const toCenter = squareToCenter(toSq, flipped);
    const headLen = Math.max(22, strokeWidth * 1.9);
    const headWidth = Math.max(20, strokeWidth * 1.75);
    const { start, end, angleRad } = shortenArrow(fromCenter, toCenter, 18, headLen * 0.72);
    const tipX = toCenter.x - Math.cos(angleRad) * 8;
    const tipY = toCenter.y - Math.sin(angleRad) * 8;
    const perpX = -Math.sin(angleRad);
    const perpY = Math.cos(angleRad);
    const baseLeftX = end.x + perpX * (headWidth / 2);
    const baseLeftY = end.y + perpY * (headWidth / 2);
    const baseRightX = end.x - perpX * (headWidth / 2);
    const baseRightY = end.y - perpY * (headWidth / 2);

    return (
      <g
        key={key}
        opacity={opacity}
        filter={opts?.isLeader || opts?.isFlash ? 'url(#wb-arrow-glow)' : undefined}
      >
        <line
          x1={start.x}
          y1={start.y}
          x2={end.x}
          y2={end.y}
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
        />
        <polygon points={`${tipX},${tipY} ${baseLeftX},${baseLeftY} ${baseRightX},${baseRightY}`} fill={color} />
        {opts?.isMine && (
          <>
            <line
              x1={start.x}
              y1={start.y}
              x2={end.x}
              y2={end.y}
              stroke="#FFFFFF"
              strokeWidth={3.5}
              strokeDasharray="10 10"
              strokeLinecap="round"
              opacity={0.92}
            />
            <circle cx={fromCenter.x} cy={fromCenter.y} r={14} fill="none" stroke="#FFFFFF" strokeWidth={4} />
          </>
        )}
      </g>
    );
  };

  return (
    <div className="relative w-full max-w-[600px] mx-auto">
      {/* Top-edge countdown progress bar */}
      <div className="h-1.5 w-full bg-borderline rounded-t-xl overflow-hidden">
        <div
          className={`h-full transition-[width] duration-75 ease-linear ${barColor}`}
          style={{ width: `${progressPct}%` }}
        />
      </div>

      {/* Board + SVG Arrow Overlay */}
      <div
        className={`relative w-full aspect-square rounded-b-xl overflow-hidden border border-t-0 shadow-2xl board-touch-guard ${
          isUrgent
            ? 'border-urgent/80'
            : canVoteNow
              ? turn === 'CHAMPION'
                ? 'border-champion/50'
                : 'border-world/50'
              : 'border-borderline'
        }`}
      >
        <Chessboard
          id="worldboard-live"
          position={fen}
          boardOrientation={orientation}
          arePiecesDraggable={canVoteNow && phase === 'VOTING'}
          onPieceDrop={handlePieceDrop}
          onSquareClick={handleSquareClick}
          customSquareStyles={customSquareStyles}
          customDarkSquareStyle={{ backgroundColor: '#1E293B' }}
          customLightSquareStyle={{ backgroundColor: '#334155' }}
          animationDuration={180}
        />

        {/* Tug-of-war SVG Arrow Overlay (800x800 flush) */}
        <svg
          viewBox={`0 0 ${BOARD_SVG_SIZE} ${BOARD_SVG_SIZE}`}
          className="absolute inset-0 w-full h-full pointer-events-none"
          aria-hidden="true"
        >
          <defs>
            <filter id="wb-arrow-glow" x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="7" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {phase === 'VOTING' &&
            [...arrowEntries].reverse().map((arrow) =>
              renderArrow(
                arrow.uci,
                arrow.color,
                arrowStrokeWidth(arrow.pct),
                arrow.isMine ? Math.max(0.75, arrowOpacity(arrow.pct)) : arrowOpacity(arrow.pct),
                `vote-${arrow.uci}`,
                { isLeader: arrow.isLeader, isMine: arrow.isMine },
              ),
            )}

          {flashArrow &&
            renderArrow(
              flashArrow.uci,
              flashArrow.isBlunder ? '#EF4444' : '#34D399',
              18,
              0.92,
              `flash-${flashArrow.ts}`,
              { isFlash: true },
            )}
        </svg>

        {/* Compact Pawn Promotion Picker (never blocks turn clock) */}
        {pendingPromotion && (
          <div className="absolute inset-0 bg-obsidian/70 backdrop-blur-[2px] flex items-center justify-center z-20 p-4">
            <div className="bg-surface border border-borderline rounded-2xl p-3 shadow-2xl flex flex-col gap-2">
              <span className="text-xs font-mono uppercase tracking-wider text-slate-400 text-center">
                Promote Pawn
              </span>
              <div className="flex items-center gap-2">
                {PROMO_PIECES.map((piece) => (
                  <button
                    key={piece.code}
                    type="button"
                    aria-label={`Promote to ${piece.label}`}
                    onClick={() => attemptMove(pendingPromotion.from, pendingPromotion.to, piece.code)}
                    className="w-12 h-12 rounded-xl border border-borderline bg-obsidian hover:border-champion text-lg font-mono font-bold text-slate-100 active:scale-95 transition"
                  >
                    {piece.glyph}
                  </button>
                ))}
              </div>
              <button
                type="button"
                onClick={() => attemptMove(pendingPromotion.from, pendingPromotion.to, 'q')}
                className="text-[11px] font-mono text-champion hover:underline py-1"
              >
                Default: Queen
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Turn / Waiting Hint Strip */}
      <div className="mt-2 flex items-center justify-between gap-2 px-1 text-xs">
        {phase === 'COOLDOWN' ? (
          <span className="font-mono text-champion-crown">
            Match over — next match starts in {Math.max(0, Math.ceil(remainingMs / 1000))}s
          </span>
        ) : canVoteNow ? (
          <span className={turn === 'CHAMPION' ? 'text-champion font-semibold' : 'text-world font-semibold'}>
            Your turn! Tap or drag a piece to vote
          </span>
        ) : (
          <span className="text-slate-400">
            Watching{' '}
            <strong className={turn === 'CHAMPION' ? 'text-champion' : 'text-world'}>
              {turn === 'CHAMPION' ? 'Champion' : 'The World'}
            </strong>{' '}
            vote · Next turn in{' '}
            <span className="font-mono text-slate-200">{Math.max(0, remainingMs / 1000).toFixed(1)}s</span>
          </span>
        )}

        {myVote && phase === 'VOTING' && (
          <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-surface border border-borderline text-slate-200 shrink-0">
            Vote: {myVote}
          </span>
        )}
      </div>
    </div>
  );
}
