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
    file_idx = chess.square_file(move.to_square)
    rank_idx = chess.square_rank(move.to_square)
    if 2 <= file_idx <= 5 and 2 <= rank_idx <= 5:
        score += 25
    return score


def _quiesce_cp(board: chess.Board, alpha: int, beta: int, depth: int, ply: int = 0) -> int:
    if board.is_checkmate():
        return -_MATE_CP + ply
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
    ):
        return 0

    in_check = board.is_check()
    # Never stand pat while in check — the side to move MUST play a legal evasion.
    if not in_check:
        stand_pat = _evaluate_cp_white(board)
        if board.turn == chess.BLACK:
            stand_pat = -stand_pat
        if depth == 0:
            return stand_pat
        if stand_pat >= beta:
            return beta
        if stand_pat > alpha:
            alpha = stand_pat
        moves = [
            m
            for m in board.legal_moves
            if board.is_capture(m) or m.promotion is not None
        ]
        moves.sort(key=lambda m: _move_order_score(board, m), reverse=True)
        moves = moves[:12]
    else:
        if depth == 0:
            # One extra check-evasion lookahead so hanging check sacs never look safe.
            moves = sorted(board.legal_moves, key=lambda m: _move_order_score(board, m), reverse=True)
            best = -_INF_CP
            for move in moves:
                board.push(move)
                score = -_quiesce_cp(board, -beta, -alpha, 0, ply + 1) if board.is_checkmate() else -(
                    _evaluate_cp_white(board) if board.turn == chess.WHITE else -_evaluate_cp_white(board)
                )
                board.pop()
                if score > best:
                    best = score
                if score >= beta:
                    return beta
                if score > alpha:
                    alpha = score
            return best if best != -_INF_CP else -_MATE_CP + ply
        moves = sorted(board.legal_moves, key=lambda m: _move_order_score(board, m), reverse=True)

    for move in moves:
        board.push(move)
        if board.is_checkmate():
            board.pop()
            return _MATE_CP - (ply + 1)
        score = -_quiesce_cp(board, -beta, -alpha, depth - 1, ply + 1)
        board.pop()
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def evaluate_tactical(board: chess.Board) -> float:
    """Static eval + mate-in-1 scan + check-aware quiescence so blunders register immediately."""
    if board.is_checkmate():
        return -MATE_SCORE if board.turn == chess.WHITE else MATE_SCORE
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
    ):
        return 0.0

    # Fast check for any immediate mate-in-1 (including non-capture mates like Fool's Mate Qh4#).
    for move in board.legal_moves:
        if board.gives_check(move):
            board.push(move)
            is_mate = board.is_checkmate()
            board.pop()
            if is_mate:
                return MATE_SCORE if board.turn == chess.WHITE else -MATE_SCORE

    cp_side = _quiesce_cp(board, -_INF_CP, _INF_CP, depth=2, ply=0)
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
) -> tuple[int, bool]:
    """Return (score_cp, saw_path_repetition). Never cache repetition-dependent scores in TT."""
    ctx.check_time()
    if ctx.aborted:
        return 0, False

    if board.is_checkmate():
        return -_MATE_CP + ply, False
    if (
        board.is_stalemate()
        or board.is_insufficient_material()
        or board.is_seventyfive_moves()
        or board.is_fivefold_repetition()
        or board.is_fifty_moves()
    ):
        return 0, False
    if ply > 0 and board.is_repetition(2):
        # Signal caller not to pollute TT with a path-dependent draw score.
        return 0, True

    if depth <= 0:
        return _quiesce_cp(board, alpha, beta, depth=2, ply=ply), False

    orig_alpha = alpha
    zkey = chess.polyglot.zobrist_hash(board)
    tt_move: chess.Move | None = None
    entry = ctx.tt.get(zkey)
    if entry is not None:
        e_depth, e_flag, e_score, tt_move = entry
        if e_depth >= depth and abs(e_score) < _MATE_CP - 1000:
            if e_flag == _TT_EXACT:
                return e_score, False
            if e_flag == _TT_LOWER and e_score > alpha:
                alpha = e_score
            elif e_flag == _TT_UPPER and e_score < beta:
                beta = e_score
            if alpha >= beta:
                return e_score, False

    moves = sorted(
        board.legal_moves,
        key=lambda m: _move_order_score(board, m, tt_move),
        reverse=True,
    )
    if not moves:
        return 0, False

    best = -_INF_CP
    best_move: chess.Move | None = moves[0]
    saw_rep = False

    for move in moves:
        board.push(move)
        child_score, child_rep = _negamax(board, depth - 1, ply + 1, -beta, -alpha, ctx)
        board.pop()
        if ctx.aborted:
            return 0, False
        score = -child_score
        if child_rep:
            saw_rep = True
        if score > best:
            best = score
            best_move = move
        if score > alpha:
            alpha = score
        if alpha >= beta:
            break

    # Only store clean, non-repetition, non-mate bounds in TT.
    if not saw_rep and abs(best) < _MATE_CP - 1000:
        if best <= orig_alpha:
            flag = _TT_UPPER
        elif best >= beta:
            flag = _TT_LOWER
        else:
            flag = _TT_EXACT
        ctx.tt[zkey] = (depth, flag, best, best_move)

    return best, saw_rep


def pick_fallback_move(
    board: chess.Board,
    rng: random.Random | None = None,
    time_budget_s: float = 0.75,
    max_depth: int = 5,
) -> chess.Move:
    """Iterative-deepening alpha-beta fallback bot with check-aware quiescence and anti-repetition."""
    legal_moves = list(board.legal_moves)
    if not legal_moves:
        raise ValueError("Cannot pick a fallback move from a terminal position.")
    if len(legal_moves) == 1:
        return legal_moves[0]

    # Always play immediate mate-in-1 instantly.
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
            child_score, _ = _negamax(board, depth - 1, 1, -beta, -alpha, ctx)
            board.pop()
            if ctx.aborted:
                break
            score = -child_score
            # Strongly discourage repeating positions when winning.
            if repeats and (side_static >= 120 or score >= 120):
                score = min(score, 0) - 220
            scored.append((score, move))
            if score > alpha:
                alpha = score

        if ctx.aborted or not scored:
            break

        scored.sort(key=lambda item: item[0], reverse=True)
        best_scored = scored
        best_pv_move = scored[0][1]

        # Forced mate found — play the fastest mate immediately.
        if best_scored[0][0] >= _MATE_CP - 500:
            break

    if not best_scored:
        return legal_moves[0]

    # When a forced mate is on the board, always pick the exact fastest mate.
    top_score = best_scored[0][0]
    if top_score >= _MATE_CP - 1000:
        return best_scored[0][1]

    pool = [move for score, move in best_scored[:3] if top_score - score <= 12]
    if not pool:
        return best_scored[0][1]
    return chooser.choice(pool)
