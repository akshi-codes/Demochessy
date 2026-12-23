from __future__ import annotations

import random
import time
from typing import Final

import chess

MATE_SCORE: Final[float] = 99.0
MAX_POSITIONAL_SCORE: Final[float] = 15.0
_MATE_CP: Final[int] = 100_000

_PIECE_VALUES: Final[dict[chess.PieceType, int]] = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20_000,
}

# Piece-square tables indexed in python-chess square order when mirrored for White
# (tables below are written visually from rank 8 down to rank 1).
_PST_PAWN: Final[tuple[int, ...]] = (
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    10, 10, 20, 30, 30, 20, 10, 10,
     5,  5, 10, 27, 27, 10,  5,  5,
     0,  0,  0, 24, 24,  0,  0,  0,
     5, -5,-10,  0,  0,-10, -5,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
)

_PST_KNIGHT: Final[tuple[int, ...]] = (
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  0,  0,  0,-20,-40,
    -30,  0, 10, 15, 15, 10,  0,-30,
    -30,  5, 15, 20, 20, 15,  5,-30,
    -30,  0, 15, 20, 20, 15,  0,-30,
    -30,  5, 10, 15, 15, 10,  5,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
)

_PST_BISHOP: Final[tuple[int, ...]] = (
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5, 10, 10,  5,  0,-10,
    -10,  5,  5, 10, 10,  5,  5,-10,
    -10,  0, 10, 10, 10, 10,  0,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  5,  0,  0,  0,  0,  5,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
)

_PST_ROOK: Final[tuple[int, ...]] = (
     0,  0,  0,  0,  0,  0,  0,  0,
     5, 10, 10, 10, 10, 10, 10,  5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  0,  5,  5,  0,  0,  0,
)

_PST_QUEEN: Final[tuple[int, ...]] = (
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  5,  5,  5,  5,  0,-10,
     -5,  0,  5,  5,  5,  5,  0, -5,
      0,  0,  5,  5,  5,  5,  0, -5,
    -10,  5,  5,  5,  5,  5,  0,-10,
    -10,  0,  5,  0,  0,  0,  0,-10,
    -20,-10,-10, -5, -5,-10,-10,-20,
)

_PST_KING_MID: Final[tuple[int, ...]] = (
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -30,-40,-40,-50,-50,-40,-40,-30,
    -20,-30,-30,-40,-40,-30,-30,-20,
    -10,-20,-20,-20,-20,-20,-20,-10,
     20, 20,  0,  0,  0,  0, 20, 20,
     20, 30, 10,  0,  0, 10, 30, 20,
)

_PST_KING_END: Final[tuple[int, ...]] = (
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 30, 40, 40, 30,-10,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-30,  0,  0,  0,  0,-30,-30,
    -50,-30,-30,-30,-30,-30,-30,-50,
)

_PST_BY_TYPE: Final[dict[chess.PieceType, tuple[int, ...]]] = {
    chess.PAWN: _PST_PAWN,
    chess.KNIGHT: _PST_KNIGHT,
    chess.BISHOP: _PST_BISHOP,
    chess.ROOK: _PST_ROOK,
    chess.QUEEN: _PST_QUEEN,
}


def _evaluate_cp_white(board: chess.Board) -> int:
    """Return centipawn evaluation from White's perspective."""
    if board.is_checkmate():
        return -_MATE_CP if board.turn == chess.WHITE else _MATE_CP
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
    ):
        return 0

    score = 0
    non_pawn_material = 0
    white_bishops = 0
    black_bishops = 0

    for piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        value = _PIECE_VALUES[piece_type]
        table = _PST_BY_TYPE[piece_type]
        white_squares = board.pieces(piece_type, chess.WHITE)
        black_squares = board.pieces(piece_type, chess.BLACK)

        if piece_type != chess.PAWN:
            non_pawn_material += (len(white_squares) + len(black_squares)) * value
        if piece_type == chess.BISHOP:
            white_bishops = len(white_squares)
            black_bishops = len(black_squares)

        for sq in white_squares:
            score += value + table[chess.square_mirror(sq)]
        for sq in black_squares:
            score -= value + table[sq]

    king_table = _PST_KING_END if non_pawn_material <= 2600 else _PST_KING_MID
    white_king = board.king(chess.WHITE)
    black_king = board.king(chess.BLACK)
    if white_king is not None:
        score += king_table[chess.square_mirror(white_king)]
    if black_king is not None:
        score -= king_table[black_king]

    if white_bishops >= 2:
        score += 30
    if black_bishops >= 2:
        score -= 30

    return score


def evaluate_board(board: chess.Board) -> float:
    """Evaluate position in pawns from White's perspective, clamped to [-15, +15] (or +/-99 for mate)."""
    cp = _evaluate_cp_white(board)
    if cp >= _MATE_CP - 1000:
        return MATE_SCORE
    if cp <= -(_MATE_CP - 1000):
        return -MATE_SCORE
    pawns = round(cp / 100.0, 2)
    return max(-MAX_POSITIONAL_SCORE, min(MAX_POSITIONAL_SCORE, pawns))


def _quiesce_cp(board: chess.Board, alpha: int, beta: int, depth: int) -> int:
    stand_pat = _evaluate_cp_white(board)
    if board.turn == chess.BLACK:
        stand_pat = -stand_pat
    if depth == 0 or board.is_game_over():
        return stand_pat
    if stand_pat >= beta:
        return beta
    if stand_pat > alpha:
        alpha = stand_pat

    tactical_moves = [
        m for m in board.legal_moves
        if board.is_capture(m) or m.promotion is not None or board.gives_check(m)
    ]
    tactical_moves.sort(key=lambda m: _move_order_score(board, m), reverse=True)
    # Cap branching per node so dense queen trades stay instantaneous.
    for move in tactical_moves[:12]:
        board.push(move)
        if board.is_checkmate():
            board.pop()
            return _MATE_CP
        score = -_quiesce_cp(board, -beta, -alpha, depth - 1)
        board.pop()
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def evaluate_tactical(board: chess.Board) -> float:
    """Static eval + shallow tactical/mate quiescence (depth 2) so hanging pieces register immediately."""
    if board.is_checkmate():
        return -MATE_SCORE if board.turn == chess.WHITE else MATE_SCORE
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
    ):
        return 0.0

    cp_side = _quiesce_cp(board, -_MATE_CP - 100, _MATE_CP + 100, depth=2)
    cp_white = cp_side if board.turn == chess.WHITE else -cp_side
    if cp_white >= _MATE_CP - 1000:
        return MATE_SCORE
    if cp_white <= -(_MATE_CP - 1000):
        return -MATE_SCORE
    pawns = round(cp_white / 100.0, 2)
    return max(-MAX_POSITIONAL_SCORE, min(MAX_POSITIONAL_SCORE, pawns))


def _move_order_score(board: chess.Board, move: chess.Move) -> int:
    score = 0
    if board.is_capture(move):
        captured = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        victim_val = _PIECE_VALUES[captured.piece_type] if captured else _PIECE_VALUES[chess.PAWN]
        attacker_val = _PIECE_VALUES[attacker.piece_type] if attacker else 100
        score += 10_000 + victim_val * 10 - attacker_val
    if move.promotion is not None:
        score += 8_000 + _PIECE_VALUES.get(move.promotion, 0)
    if board.gives_check(move):
        score += 500
    # Slight central nudge for quieter move ordering
    file_idx = chess.square_file(move.to_square)
    rank_idx = chess.square_rank(move.to_square)
    if 2 <= file_idx <= 5 and 2 <= rank_idx <= 5:
        score += 20
    return score


def _negamax(
    board: chess.Board,
    depth: int,
    alpha: int,
    beta: int,
    deadline: float,
) -> int:
    if depth == 0 or board.is_game_over() or time.monotonic() >= deadline:
        cp = _evaluate_cp_white(board)
        return cp if board.turn == chess.WHITE else -cp

    best = -_MATE_CP - 100
    moves = sorted(board.legal_moves, key=lambda m: _move_order_score(board, m), reverse=True)
    for move in moves:
        board.push(move)
        score = -_negamax(board, depth - 1, -beta, -alpha, deadline)
        board.pop()
        if score > best:
            best = score
        if score > alpha:
            alpha = score
        if alpha >= beta:
            break
    return best


def pick_fallback_move(
    board: chess.Board,
    rng: random.Random | None = None,
    time_budget_s: float = 0.15,
) -> chess.Move:
    """Pick a sensible ~1200 Elo move using depth-2 alpha-beta with slight top-3 variety."""
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        raise ValueError("Cannot pick a fallback move from a terminal position.")
    if len(legal_moves) == 1:
        return legal_moves[0]

    chooser = rng if rng is not None else random.Random()
    deadline = time.monotonic() + time_budget_s

    ordered = sorted(legal_moves, key=lambda m: _move_order_score(board, m), reverse=True)
    scored: list[tuple[int, chess.Move]] = []
    alpha = -_MATE_CP - 100
    beta = _MATE_CP + 100

    for move in ordered:
        board.push(move)
        if board.is_checkmate():
            board.pop()
            return move
        score = -_negamax(board, 1, -beta, -alpha, deadline)
        board.pop()
        scored.append((score, move))
        if score > alpha:
            alpha = score

    scored.sort(key=lambda item: item[0], reverse=True)
    best_score = scored[0][0]
    pool = [item for item in scored[:3] if best_score - item[0] <= 60]
    if not pool:
        return scored[0][1]

    weights = [1.0 / (idx + 1) for idx in range(len(pool))]
    return chooser.choices([move for _, move in pool], weights=weights, k=1)[0]
