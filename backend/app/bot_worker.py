from __future__ import annotations

import asyncio
import logging
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import chess

from app.chess_eval import pick_fallback_move

_logger = logging.getLogger("worldboard.bot")


def compute_fallback_move_uci(
    start_fen: str,
    move_stack_ucis: list[str],
    time_budget_s: float,
) -> str:
    """Top-level picklable worker that rebuilds full move history for anti-repetition search."""
    board = chess.Board(start_fen)
    for uci in move_stack_ucis:
        board.push(chess.Move.from_uci(uci))
    return pick_fallback_move(board, time_budget_s=time_budget_s).uci()


def _serialize_board(board: chess.Board) -> tuple[str, list[str]]:
    # Preserve full move stack so is_repetition(2) works identically inside subprocess.
    copy = board.copy(stack=True)
    moves: list[str] = []
    while copy.move_stack:
        moves.append(copy.pop().uci())
    moves.reverse()
    return copy.fen(), moves


def _instant_safe_move(board: chess.Board) -> chess.Move:
    """Ultra-fast deterministic fallback if the bot worker times out or restarts."""
    legal = list(board.legal_moves)
    for move in legal:
        board.push(move)
        is_mate = board.is_checkmate()
        board.pop()
        if is_mate:
            return move
    for move in legal:
        if board.is_capture(move) or move.promotion is not None:
            return move
    return legal[0]


class BotExecutor:
    """Runs the fallback chess engine in a dedicated process so Python's GIL never stutters ticks."""

    def __init__(self, use_process_pool: bool = True) -> None:
        self._use_process_pool = use_process_pool
        self._pool: ProcessPoolExecutor | None = None

    def _ensure_pool(self) -> ProcessPoolExecutor:
        if self._pool is None:
            self._pool = ProcessPoolExecutor(max_workers=1)
        return self._pool

    def _reset_pool(self) -> None:
        if self._pool is not None:
            try:
                self._pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            self._pool = None

    async def pick_move(
        self,
        board: chess.Board,
        timeout_s: float = 1.2,
    ) -> chess.Move:
        start_fen, move_stack_ucis = _serialize_board(board)
        search_budget = max(0.15, min(0.75, timeout_s - 0.35))
        loop = asyncio.get_running_loop()

        try:
            if self._use_process_pool:
                pool = self._ensure_pool()
                uci = await asyncio.wait_for(
                    loop.run_in_executor(
                        pool,
                        compute_fallback_move_uci,
                        start_fen,
                        move_stack_ucis,
                        search_budget,
                    ),
                    timeout=timeout_s,
                )
            else:
                uci = await asyncio.wait_for(
                    asyncio.to_thread(
                        compute_fallback_move_uci,
                        start_fen,
                        move_stack_ucis,
                        search_budget,
                    ),
                    timeout=timeout_s,
                )
            chosen = chess.Move.from_uci(uci)
            if chosen in board.legal_moves:
                return chosen
        except (asyncio.TimeoutError, BrokenProcessPool, OSError, RuntimeError, ValueError) as exc:
            _logger.warning("Bot worker fell back to instant legal move (%s)", type(exc).__name__)
            if isinstance(exc, BrokenProcessPool):
                self._reset_pool()

        return _instant_safe_move(board.copy(stack=False))

    def shutdown(self) -> None:
        if self._pool is not None:
            try:
                self._pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            self._pool = None
