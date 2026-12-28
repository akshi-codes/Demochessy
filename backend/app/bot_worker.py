from __future__ import annotations

import asyncio
import logging
import os
import shutil
import threading
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool

import chess
import chess.engine

from app.chess_eval import pick_fallback_move

_logger = logging.getLogger("worldboard.bot")
_DEFAULT_STOCKFISH_PATHS = (
    "/usr/games/stockfish",
    "/usr/local/bin/stockfish",
    "/usr/bin/stockfish",
)


def resolve_stockfish_path(configured_path: str = "") -> str | None:
    """Locate a runnable Stockfish binary, checking explicit path, PATH, and Debian defaults."""
    candidates: list[str] = []
    if configured_path.strip():
        candidates.append(configured_path.strip())
    found = shutil.which("stockfish")
    if found:
        candidates.append(found)
    candidates.extend(_DEFAULT_STOCKFISH_PATHS)

    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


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
    """Ultra-fast deterministic fallback if both Stockfish and Python worker fail."""
    legal = list(board.legal_moves)
    for move in legal:
        board.push(move)
        is_mate = board.is_checkmate()
        board.pop()
        if is_mate:
            return move

    # Avoid hanging the moved piece when falling back blindly.
    opponent = not board.turn
    safe_moves: list[chess.Move] = []
    for move in legal:
        board.push(move)
        attacked = board.is_attacked_by(opponent, move.to_square)
        board.pop()
        if not attacked:
            safe_moves.append(move)

    pool = safe_moves or legal
    for move in pool:
        if board.is_capture(move) or move.promotion is not None:
            return move
    return pool[0]


class _StockfishRunner:
    """Thread-safe persistent Stockfish UCI runner tuned for low-RAM single-core VMs."""

    def __init__(self, binary_path: str, elo: int = 1600) -> None:
        self.binary_path = binary_path
        self.elo = elo
        self._lock = threading.Lock()
        self._engine: chess.engine.SimpleEngine | None = None

    def _build_engine(self) -> chess.engine.SimpleEngine:
        engine = chess.engine.SimpleEngine.popen_uci(self.binary_path)
        config: dict[str, object] = {}
        options = engine.options
        if "Threads" in options:
            config["Threads"] = 1
        if "Hash" in options:
            config["Hash"] = 16
        if "UCI_LimitStrength" in options:
            config["UCI_LimitStrength"] = True
        if "UCI_Elo" in options:
            opt = options["UCI_Elo"]
            min_elo = opt.min if opt.min is not None else 1320
            max_elo = opt.max if opt.max is not None else 3190
            config["UCI_Elo"] = max(min_elo, min(max_elo, self.elo))
        if config:
            engine.configure(config)
        _logger.info(
            "Stockfish bot initialized (%s, elo=%s)",
            self.binary_path,
            config.get("UCI_Elo", "default"),
        )
        return engine

    def pick_move_sync(self, board: chess.Board, time_limit_s: float) -> chess.Move:
        with self._lock:
            if self._engine is None:
                self._engine = self._build_engine()
            try:
                result = self._engine.play(board, chess.engine.Limit(time=time_limit_s))
            except Exception:
                self._close_locked()
                raise
            if result.move is None:
                raise RuntimeError("Stockfish returned no move.")
            return result.move

    def _close_locked(self) -> None:
        if self._engine is not None:
            try:
                self._engine.quit()
            except Exception:
                try:
                    self._engine.close()
                except Exception:
                    pass
            self._engine = None

    def close(self) -> None:
        with self._lock:
            self._close_locked()


class BotExecutor:
    """Runs Stockfish (when installed) or the pure-Python fallback engine off the event loop."""

    def __init__(
        self,
        use_process_pool: bool = True,
        bot_elo: int = 1600,
        stockfish_path: str = "",
        use_stockfish: bool = True,
    ) -> None:
        self._use_process_pool = use_process_pool
        self._bot_elo = bot_elo
        self._pool: ProcessPoolExecutor | None = None
        resolved_sf = resolve_stockfish_path(stockfish_path) if use_stockfish else None
        self._stockfish: _StockfishRunner | None = (
            _StockfishRunner(resolved_sf, elo=bot_elo) if resolved_sf else None
        )
        if self._stockfish is None and use_stockfish:
            _logger.info("Stockfish binary not found; using pure-Python fallback bot.")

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
        # Try Stockfish first when available (faster, much stronger, low CPU on 1-core VMs).
        if self._stockfish is not None:
            sf_limit = max(0.05, min(0.25, timeout_s - 0.35))
            try:
                move = await asyncio.wait_for(
                    asyncio.to_thread(
                        self._stockfish.pick_move_sync,
                        board.copy(stack=True),
                        sf_limit,
                    ),
                    timeout=timeout_s,
                )
                if move in board.legal_moves:
                    return move
            except Exception as exc:
                _logger.warning("Stockfish failed (%s); falling back to Python bot.", type(exc).__name__)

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
        if self._stockfish is not None:
            self._stockfish.close()
        if self._pool is not None:
            try:
                self._pool.shutdown(wait=False, cancel_futures=True)
            except Exception:
                pass
            self._pool = None
