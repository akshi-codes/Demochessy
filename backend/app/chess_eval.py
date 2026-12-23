from __future__ import annotations

import random
import time
from typing import Final

import chess
import chess.polyglot

MATE_SCORE: Final[float] = 99.0
MAX_POSITIONAL_SCORE: Final[float] = 15.0
_MATE_CP: Final[int] = 100_000
_INF_CP: Final[int] = 1_000_000

_TT_EXACT: Final[int] = 0
_TT_LOWER: Final[int] = 1
_TT_UPPER: Final[int] = 2

_PIECE_VALUES: Final[dict[chess.PieceType, int]] = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 335,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 20_000,
}

# Piece-square tables written visually from rank 8 down to rank 1 (White perspective).
_PST_PAWN: Final[tuple[int, ...]] = (
     0,  0,  0,  0,  0,  0,  0,  0,
    50, 50, 50, 50, 50, 50, 50, 50,
    12, 12, 22, 32, 32, 22, 12, 12,
     6,  6, 12, 28, 28, 12,  6,  6,
     0,  0,  4, 25, 25,  4,  0,  0,
     5, -4,-10,  2,  2,-10, -4,  5,
     5, 10, 10,-20,-20, 10, 10,  5,
     0,  0,  0,  0,  0,  0,  0,  0,
)

_PST_KNIGHT: Final[tuple[int, ...]] = (
    -50,-40,-30,-30,-30,-30,-40,-50,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -30,  5, 12, 18, 18, 12,  5,-30,
    -30,  8, 18, 22, 22, 18,  8,-30,
    -30,  4, 18, 22, 22, 18,  4,-30,
    -30,  6, 12, 16, 16, 12,  6,-30,
    -40,-20,  0,  5,  5,  0,-20,-40,
    -50,-40,-30,-30,-30,-30,-40,-50,
)

_PST_BISHOP: Final[tuple[int, ...]] = (
    -20,-10,-10,-10,-10,-10,-10,-20,
    -10,  4,  0,  0,  0,  0,  4,-10,
    -10,  0,  8, 12, 12,  8,  0,-10,
    -10,  6,  8, 12, 12,  8,  6,-10,
    -10,  2, 10, 12, 12, 10,  2,-10,
    -10, 10, 10, 10, 10, 10, 10,-10,
    -10,  8,  0,  0,  0,  0,  8,-10,
    -20,-10,-10,-10,-10,-10,-10,-20,
)

_PST_ROOK: Final[tuple[int, ...]] = (
     0,  0,  2,  6,  6,  2,  0,  0,
     8, 14, 14, 14, 14, 14, 14,  8,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
    -5,  0,  0,  0,  0,  0,  0, -5,
     0,  0,  2,  8,  8,  2,  0,  0,
)

_PST_QUEEN: Final[tuple[int, ...]] = (
    -20,-10,-10, -5, -5,-10,-10,-20,
    -10,  0,  0,  0,  0,  0,  0,-10,
    -10,  0,  6,  6,  6,  6,  0,-10,
     -5,  0,  6,  6,  6,  6,  0, -5,
      0,  0,  6,  6,  6,  6,  0, -5,
    -10,  6,  6,  6,  6,  6,  0,-10,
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
     20, 32, 12,  0,  0, 12, 32, 20,
)

_PST_KING_END: Final[tuple[int, ...]] = (
    -50,-40,-30,-20,-20,-30,-40,-50,
    -30,-20,-10,  0,  0,-10,-20,-30,
    -30,-10, 20, 30, 30, 20,-10,-30,
    -30,-10, 30, 42, 42, 30,-10,-30,
    -30,-10, 30, 42, 42, 30,-10,-30,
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

# Center Manhattan distance (0 in center d4/e4/d5/e5, 6 in corners) for endgame mop-up.
def _center_distance(sq: chess.Square) -> int:
    f = chess.square_file(sq)
    r = chess.square_rank(sq)
    df = max(3 - f, f - 4, 0)
    dr = max(3 - r, r - 4, 0)
    return df + dr


def _king_distance(a: chess.Square, b: chess.Square) -> int:
    return max(
        abs(chess.square_file(a) - chess.square_file(b)),
        abs(chess.square_rank(a) - chess.square_rank(b)),
    )


def _mop_up_bonus(
    white_king: chess.Square | None,
    black_king: chess.Square | None,
    score_white: int,
    non_pawn_material: int,
) -> int:
    """Reward driving the losing king to the edge and closing king distance in winning endgames."""
    if white_king is None or black_king is None or non_pawn_material > 2800:
        return 0
    if score_white >= 250:
        return _center_distance(black_king) * 14 + (14 - _king_distance(white_king, black_king)) * 6
    if score_white <= -250:
        return -(_center_distance(white_king) * 14 + (14 - _king_distance(white_king, black_king)) * 6)
    return 0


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

    # Passed pawn bonus helps convert endgames cleanly instead of shuffling.
    white_pawns = board.pieces(chess.PAWN, chess.WHITE)
    black_pawns = board.pieces(chess.PAWN, chess.BLACK)
    for sq in white_pawns:
        f = chess.square_file(sq)
        r = chess.square_rank(sq)
        if not any(
            abs(chess.square_file(bsq) - f) <= 1 and chess.square_rank(bsq) > r
            for bsq in black_pawns
        ):
            score += 12 + r * r * 3
    for sq in black_pawns:
        f = chess.square_file(sq)
        r = chess.square_rank(sq)
        if not any(
            abs(chess.square_file(wsq) - f) <= 1 and chess.square_rank(wsq) < r
            for wsq in white_pawns
        ):
            dist = 7 - r
            score -= 12 + dist * dist * 3

    king_table = _PST_KING_END if non_pawn_material <= 2600 else _PST_KING_MID
    white_king = board.king(chess.WHITE)
    black_king = board.king(chess.BLACK)
    if white_king is not None:
        score += king_table[chess.square_mirror(white_king)]
    if black_king is not None:
        score -= king_table[black_king]

    if white_bishops >= 2:
        score += 35
    if black_bishops >= 2:
        score -= 35

    score += _mop_up_bonus(white_king, black_king, score, non_pawn_material)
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


def _move_order_score(
    board: chess.Board,
    move: chess.Move,
    pv_move: chess.Move | None = None,
) -> int:
    if pv_move is not None and move == pv_move:
        return 1_000_000
    score = 0
    if board.is_capture(move):
        captured = board.piece_at(move.to_square)
        attacker = board.piece_at(move.from_square)
        victim_val = _PIECE_VALUES[captured.piece_type] if captured else _PIECE_VALUES[chess.PAWN]
        attacker_val = _PIECE_VALUES[attacker.piece_type] if attacker else 100
        score += 100_000 + victim_val * 10 - attacker_val
    if move.promotion is not None:
        score += 80_000 + _PIECE_VALUES.get(move.promotion, 0)
    if board.gives_check(move):
        score += 2_000
    # Slight central nudge for quiet move ordering.
    file_idx = chess.square_file(move.to_square)
    rank_idx = chess.square_rank(move.to_square)
    if 2 <= file_idx <= 5 and 2 <= rank_idx <= 5:
        score += 25
    return score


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
        m
        for m in board.legal_moves
        if board.is_capture(m) or m.promotion is not None or board.gives_check(m)
    ]
    tactical_moves.sort(key=lambda m: _move_order_score(board, m), reverse=True)
    for move in tactical_moves[:10]:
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


class _SearchContext:
    def __init__(self, deadline: float) -> None:
        self.deadline = deadline
        self.aborted = False
        self.nodes = 0
        self.tt: dict[int, tuple[int, int, int, chess.Move | None]] = {}

    def check_time(self) -> None:
        self.nodes += 1
        if (self.nodes & 127) == 0 and time.monotonic() >= self.deadline:
            self.aborted = True


def _negamax(
    board: chess.Board,
    depth: int,
    ply: int,
    alpha: int,
    beta: int,
    ctx: _SearchContext,
) -> int:
    ctx.check_time()
    if ctx.aborted:
        return 0

    if board.is_checkmate():
        return -_MATE_CP + ply
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
        or board.is_fifty_moves()
    ):
        return 0
    # Treat a repeated position as a draw inside search so winning sides never shuffle into 3-fold.
    if ply > 0 and board.is_repetition(2):
        return 0

    if depth <= 0:
        return _quiesce_cp(board, alpha, beta, depth=2)

    orig_alpha = alpha
    zkey = chess.polyglot.zobrist_hash(board)
    tt_move: chess.Move | None = None
    entry = ctx.tt.get(zkey)
    if entry is not None:
        e_depth, e_flag, e_score, tt_move = entry
        if e_depth >= depth:
            if e_flag == _TT_EXACT:
                return e_score
            if e_flag == _TT_LOWER and e_score > alpha:
                alpha = e_score
            elif e_flag == _TT_UPPER and e_score < beta:
                beta = e_score
            if alpha >= beta:
                return e_score

    moves = sorted(board.legal_moves, key=lambda m: _move_order_score(board, m, tt_move), reverse=True)
    if not moves:
        return 0

    best = -_INF_CP
    best_move: chess.Move | None = moves[0]

    for move in moves:
        board.push(move)
        score = -_negamax(board, depth - 1, ply + 1, -beta, -alpha, ctx)
        board.pop()
        if ctx.aborted:
            return 0
        if score > best:
            best = score
            best_move = move
        if score > alpha:
            alpha = score
        if alpha >= beta:
            break

    if best <= orig_alpha:
        flag = _TT_UPPER
    elif best >= beta:
        flag = _TT_LOWER
    else:
        flag = _TT_EXACT
    ctx.tt[zkey] = (depth, flag, best, best_move)
    return best


def pick_fallback_move(
    board: chess.Board,
    rng: random.Random | None = None,
    time_budget_s: float = 0.45,
    max_depth: int = 4,
) -> chess.Move:
    """Iterative-deepening alpha-beta fallback bot (~1500 Elo feel) with anti-repetition."""
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        raise ValueError("Cannot pick a fallback move from a terminal position.")
    if len(legal_moves) == 1:
        return legal_moves[0]

    # Immediate mate-in-1 check first.
    for move in legal_moves:
        board.push(move)
        is_mate = board.is_checkmate()
        board.pop()
        if is_mate:
            return move

    chooser = rng if rng is not None else random.Random()
    ctx = _SearchContext(deadline=time.monotonic() + time_budget_s)
    static_white = _evaluate_cp_white(board)
    side_static = static_white if board.turn == chess.WHITE else -static_white

    best_pv_move: chess.Move | None = None
    best_scored: list[tuple[int, chess.Move]] = []

    for depth in range(1, max_depth + 1):
        ordered = sorted(
            legal_moves,
            key=lambda m: _move_order_score(board, m, best_pv_move),
            reverse=True,
        )
        scored: list[tuple[int, chess.Move]] = []
        alpha = -_INF_CP
        beta = _INF_CP

        for move in ordered:
            board.push(move)
            repeats = board.is_repetition(2) or board.is_repetition(3)
            score = -_negamax(board, depth - 1, 1, -beta, -alpha, ctx)
            board.pop()
            if ctx.aborted:
                break
            # Strongly discourage repeating positions when winning.
            if repeats and (side_static >= 120 or score >= 120):
                score = min(score, 0) - 180
            scored.append((score, move))
            if score > alpha:
                alpha = score

        if ctx.aborted or not scored:
            break

        scored.sort(key=lambda item: item[0], reverse=True)
        best_scored = scored
        best_pv_move = scored[0][1]

        # Forced mate found — stop deepening early.
        if best_scored[0][0] >= _MATE_CP - 100:
            break

    if not best_scored:
        return legal_moves[0]

    # Pick tightly among moves within 15cp of best so it plays strongly without feeling robotic.
    top_score = best_scored[0][0]
    pool = [move for score, move in best_scored[:3] if top_score - score <= 15]
    if not pool:
        return best_scored[0][1]
    return chooser.choice(pool)
