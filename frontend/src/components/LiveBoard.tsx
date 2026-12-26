import { useEffect, useMemo, useState } from 'react';
import { Chess, type Square } from 'chess.js';
import { Chessboard } from 'react-chessboard';
import type { CandidateMove, FlashArrow, MoveRecord, Phase, PromoPiece, Team } from '../types';
import {
  BOARD_SVG_SIZE,
  arrowOpacity,
  arrowStrokeWidth,
  buildArrowGeometry,
} from '../utils/boardCoords';
import { CUSTOM_CHESS_PIECES } from '../utils/customPieces';
import { ChessPieceIcon } from './ChessPieceIcon';

interface LiveBoardProps {
  fen: string;
  ply: number;
  phase: Phase;
  turn: Team;
  canVoteNow: boolean;
  orientation: 'white' | 'black';
  candidates: CandidateMove[];
  myVote: string | null;
  defaultPromotion: PromoPiece;
  lastMove: MoveRecord | null;
  flashArrow: FlashArrow | null;
  inCheck: boolean;
  remainingMs: number;
  turnDurationMs: number;
  connectionNotice?: string | null;
  onCastVote: (uci: string) => void;
}

export function LiveBoard({
  fen,
  ply,
  phase,
  turn,
  canVoteNow,
  orientation,
  candidates,
  myVote,
  defaultPromotion,
  lastMove,
  flashArrow,
  inCheck,
  remainingMs,
  turnDurationMs,
  connectionNotice,
  onCastVote,
}: LiveBoardProps) {
  const [selectedSquare, setSelectedSquare] = useState<Square | null>(null);

  const game = useMemo(() => {
    const instance = new Chess();
    try {
      instance.load(fen);
    } catch {
      // Keep start position if transient FEN invalid.
    }
    return instance;
  }, [fen]);

  // Clear local selection whenever the turn rolls over.
  useEffect(() => {
    setSelectedSquare(null);
  }, [ply, phase]);

  const flipped = orientation === 'black';
  const progressPct = Math.max(0, Math.min(100, (remainingMs / Math.max(1, turnDurationMs)) * 100));
  const isUrgent = phase === 'VOTING' && remainingMs <= 3000 && remainingMs > 0;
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

  const attemptMove = (from: string, to: string): boolean => {
    if (!canVoteNow || phase !== 'VOTING') return false;
    const matches = game
      .moves({ square: from as Square, verbose: true })
      .filter((m) => m.to === to);
    if (matches.length === 0) return false;

    const isPromotion = matches.some((m) => m.promotion);
    // Automatically use the team's advance promotion poll winner (defaults to Queen).
    const promoSuffix = isPromotion ? defaultPromotion : '';
    onCastVote(`${from}${to}${promoSuffix}`);
    setSelectedSquare(null);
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
        backgroundColor:
          turn === 'CHAMPION' ? 'rgba(248, 250, 252, 0.30)' : 'rgba(148, 163, 184, 0.32)',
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

  // Voting phase: calm cool slate-silver (yours pops crisp ivory); final move: bright green!
  const activeColorHex = '#CBD5E1';
  const activeOutlineHex = '#0B0E14';
  const activeMineDashHex = '#0B0E14';

  // Build arrows from top-5 candidates, plus ensure user's own vote is visible even if outside top 5.
  const arrowEntries = useMemo(() => {
    const list = candidates.slice(0, 5).map((cand, idx) => ({
      uci: cand.uci,
      pct: cand.pct,
      isLeader: idx === 0,
      isMine: myVote === cand.uci,
      color: myVote === cand.uci ? '#F8FAFC' : activeColorHex,
      outline: activeOutlineHex,
    }));

    if (myVote && myVote.length >= 4 && !list.some((item) => item.uci === myVote)) {
      list.push({
        uci: myVote,
        pct: 8,
        isLeader: false,
        isMine: true,
        color: '#F8FAFC',
        outline: activeOutlineHex,
      });
    }
    return list;
  }, [candidates, myVote, activeColorHex, activeOutlineHex]);

  const renderArrow = (
    uci: string,
    color: string,
    outline: string,
    strokeWidth: number,
    opacity: number,
    key: string,
    opts?: { isLeader?: boolean; isMine?: boolean; isFlash?: boolean },
  ) => {
    const fromSq = uci.slice(0, 2);
    const toSq = uci.slice(2, 4);
    if (fromSq.length !== 2 || toSq.length !== 2) return null;

    const headLen = Math.max(22, strokeWidth * 1.9);
    const headWidth = Math.max(20, strokeWidth * 1.75);
    const { fromCenter, start, elbow, end, tip, angleRad } = buildArrowGeometry(
      fromSq,
      toSq,
      flipped,
      18,
      headLen * 0.72,
    );
    const perpX = -Math.sin(angleRad);
    const perpY = Math.cos(angleRad);
    const baseLeftX = end.x + perpX * (headWidth / 2);
    const baseLeftY = end.y + perpY * (headWidth / 2);
    const baseRightX = end.x - perpX * (headWidth / 2);
    const baseRightY = end.y - perpY * (headWidth / 2);

    const pathD = elbow
      ? `M ${start.x} ${start.y} L ${elbow.x} ${elbow.y} L ${end.x} ${end.y}`
      : `M ${start.x} ${start.y} L ${end.x} ${end.y}`;

    return (
      <g
        key={key}
        opacity={opacity}
        filter={opts?.isLeader || opts?.isFlash ? 'url(#wb-arrow-glow)' : undefined}
      >
        {/* High-contrast outline so both white and black arrows pop on every square */}
        <path
          d={pathD}
          fill="none"
          stroke={outline}
          strokeWidth={strokeWidth + 4}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <polygon
          points={`${tip.x},${tip.y} ${baseLeftX},${baseLeftY} ${baseRightX},${baseRightY}`}
          fill={outline}
          stroke={outline}
          strokeWidth={4}
          strokeLinejoin="round"
        />
        <path
          d={pathD}
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <polygon
          points={`${tip.x},${tip.y} ${baseLeftX},${baseLeftY} ${baseRightX},${baseRightY}`}
          fill={color}
        />
        {opts?.isMine && (
          <>
            <path
              d={pathD}
              fill="none"
              stroke={activeMineDashHex}
              strokeWidth={3.5}
              strokeDasharray="10 10"
              strokeLinecap="round"
              strokeLinejoin="round"
              opacity={0.95}
            />
            <circle cx={fromCenter.x} cy={fromCenter.y} r={14} fill="none" stroke={color} strokeWidth={4} />
          </>
        )}
      </g>
    );
  };

  const hasActivePromoMove = useMemo(() => {
    if (!canVoteNow || phase !== 'VOTING') return false;
    return game.moves({ verbose: true }).some((m) => Boolean(m.promotion));
  }, [game, canVoteNow, phase]);

  return (
    <div className="relative w-full max-w-[600px] mx-auto">
      {/* Fixed-height countdown bar (no layout shift) */}
      <div className="h-2 w-full bg-borderline rounded-t-xl overflow-hidden">
        <div
          className={`h-full transition-[width] duration-75 ease-linear ${barColor}`}
          style={{ width: `${progressPct}%` }}
        />
      </div>

      {/* Board + SVG Arrow Overlay */}
      <div
        className={`relative w-full aspect-square rounded-b-xl overflow-hidden border border-t-0 shadow-2xl board-touch-guard transition-colors ${
          isUrgent
            ? 'border-urgent'
            : canVoteNow
              ? turn === 'CHAMPION'
                ? 'border-champion/50'
                : 'border-world/50'
              : 'border-borderline'
        }`}
      >
        <Chessboard
          id="demochessy-live"
          position={fen}
          boardOrientation={orientation}
          arePiecesDraggable={canVoteNow && phase === 'VOTING'}
          onPieceDrop={handlePieceDrop}
          onSquareClick={handleSquareClick}
          customSquareStyles={customSquareStyles}
          customDarkSquareStyle={{ backgroundColor: '#36404F' }}
          customLightSquareStyle={{ backgroundColor: '#5F6B7C' }}
          customPieces={CUSTOM_CHESS_PIECES}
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
                arrow.outline,
                arrowStrokeWidth(arrow.pct),
                arrow.isMine ? Math.max(0.82, arrowOpacity(arrow.pct)) : arrowOpacity(arrow.pct),
                `vote-${arrow.uci}`,
                { isLeader: arrow.isLeader, isMine: arrow.isMine },
              ),
            )}

          {flashArrow &&
            renderArrow(
              flashArrow.uci,
              '#22C55E',
              '#052E16',
              20,
              0.96,
              `flash-${flashArrow.ts}`,
              { isFlash: true },
            )}
        </svg>

        {/* Pulsing red perimeter outline in final 3s (pieces stay 100% still) */}
        {isUrgent && (
          <div
            aria-hidden="true"
            className="absolute inset-0 pointer-events-none rounded-b-xl ring-[4px] ring-inset ring-urgent animate-pulse-urgent z-10"
          />
        )}

        {/* Full-width notice strip across ranks 4 and 5 (exact middle 25% of board) */}
        {connectionNotice && (
          <div
            role="status"
            aria-live="polite"
            className="absolute inset-x-0 top-[37.5%] h-[25%] z-20 flex items-center justify-center px-4 bg-obsidian/90 backdrop-blur-sm border-y border-amber-400/50 text-center pointer-events-none"
          >
            <span className="text-sm sm:text-base font-semibold text-amber-200 tracking-tight">
              {connectionNotice}
            </span>
          </div>
        )}
      </div>

      {/* Minimal status line (no second numeric timer) */}
      <div className="mt-1.5 flex items-center justify-between gap-2 px-1 text-xs min-h-[22px]">
        {phase === 'COOLDOWN' ? (
          <span className="font-mono text-champion-crown">Next game soon</span>
        ) : canVoteNow ? (
          <span className={turn === 'CHAMPION' ? 'text-champion font-medium' : 'text-world font-medium'}>
            Your move
          </span>
        ) : (
          <span className="text-slate-500 font-mono">
            {turn === 'CHAMPION' ? 'White' : 'Black'} voting
          </span>
        )}

        <div className="flex items-center gap-1.5 shrink-0">
          {hasActivePromoMove && (
            <span
              className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-surface border border-borderline text-[10px] font-mono text-slate-300"
              title="Team promotion choice"
            >
              <ChessPieceIcon
                piece={defaultPromotion}
                color={turn === 'CHAMPION' ? 'w' : 'b'}
                className="w-4 h-4"
              />
            </span>
          )}
          {myVote && phase === 'VOTING' && (
            <span className="font-mono text-[11px] px-2 py-0.5 rounded-full bg-surface border border-borderline text-slate-200">
              {myVote}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
