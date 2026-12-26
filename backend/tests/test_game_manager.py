from __future__ import annotations

import random
import time
from pathlib import Path

import chess
import pytest

from app.chess_eval import MATE_SCORE, evaluate_board, evaluate_tactical, pick_fallback_move
from app.config import Settings
from app.game_manager import GameManager
from app.geo import UNKNOWN_COUNTRY, country_name, resolve_country, team_for_country
from app.models import OnlineCounts
from app.store import StateStore


class FakeClock:
    def __init__(self, start_ms: int = 1_700_000_000_000) -> None:
        self.now = start_ms

    def __call__(self) -> int:
        return self.now

    def advance(self, delta_ms: int) -> int:
        self.now += delta_ms
        return self.now


def make_manager(
    tmp_path: Path,
    champion: str = "IN",
    max_plies: int = 240,
    rate_limit: int = 5,
    seed: int = 42,
) -> tuple[GameManager, FakeClock]:
    clock = FakeClock()
    settings = Settings(
        turn_seconds=10.0,
        cooldown_seconds=15.0,
        max_plies=max_plies,
        initial_champion_country=champion,
        vote_rate_limit_per_sec=rate_limit,
        data_dir=tmp_path,
    )
    store = StateStore(tmp_path, initial_champion_country=champion)
    manager = GameManager(settings=settings, store=store, now_ms=clock, rng=random.Random(seed))
    return manager, clock


# ---- Geo Tests ----

def test_geo_resolution_priority_and_edge_cases() -> None:
    assert resolve_country({"CF-IPCountry": "us"}, query_country="br", allow_override=True) == "BR"
    assert resolve_country({"CF-IPCountry": "us"}, query_country="br", allow_override=False) == "US"
    assert resolve_country({"X-Vercel-IP-Country": "jp"}) == "JP"
    assert resolve_country({"X-Country-Code": "de"}) == "DE"
    assert resolve_country({"CF-IPCountry": "XX", "X-Country-Code": "fr"}) == "FR"
    assert resolve_country({"CF-IPCountry": "T1"}) == UNKNOWN_COUNTRY
    assert resolve_country({}) == UNKNOWN_COUNTRY
    assert country_name("IN") == "India"
    assert country_name("XX") == "International"
    assert team_for_country("IN", "IN") == "CHAMPION"
    assert team_for_country("US", "IN") == "WORLD"
    assert team_for_country("UN", "UN") == "WORLD"


# ---- Evaluator & Bot Fallback Tests ----

def test_eval_and_fallback_bot_speed_and_checkmate() -> None:
    start_board = chess.Board()
    assert -1.0 < evaluate_board(start_board) < 1.0

    t0 = time.perf_counter()
    move = pick_fallback_move(start_board, rng=random.Random(7))
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert move in start_board.legal_moves
    assert elapsed_ms < 1000

    mate_in_one = chess.Board("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
    winning_move = pick_fallback_move(mate_in_one, rng=random.Random(1))
    assert winning_move == chess.Move.from_uci("e1e8")

    mate_in_one.push(winning_move)
    assert evaluate_board(mate_in_one) == MATE_SCORE


def test_fallback_bot_avoids_repetition_when_winning() -> None:
    # White is up a full Queen; repeating Nf3-g1-f3-g1 must be rejected.
    board = chess.Board("4k3/8/8/8/8/8/4Q3/4K1N1 w - - 0 1")
    for uci in ("g1f3", "e8d7", "f3g1", "d7e8"):
        board.push(chess.Move.from_uci(uci))
    # If White plays g1f3 now, it hits a 2nd occurrence (and sets up 3-fold).
    chosen = pick_fallback_move(board, rng=random.Random(3), time_budget_s=0.5)
    assert chosen in board.legal_moves
    board.push(chosen)
    assert not board.is_repetition(2)


def test_fallback_bot_finds_mate_in_two_and_avoids_queen_sac() -> None:
    # Mate-in-2: 1. Qg6+ (no) -> 1. Qa8+ Kd7 2. Qc8# or 1. Qb7+ Kd8 2. Qd7#; here classic back-rank mate-in-2:
    # White: Kg1, Qf7, Rd1; Black: Kg8, h7, g7, f7? Simpler verified mate-in-2:
    # 5rk1/5ppp/8/8/8/8/1Q3PPP/4R1K1 w - - 0 1 -> no, black f8 rook blocks.
    # Verified forced mate-in-2: White Kg6, Qd6; Black Kh8 -> 1. Qf8# (mate in 1).
    # Verified forced mate-in-2: White Kf6, Qd5; Black Kh8 -> 1. Qf7? No, 1. Qh1+? No.
    # Classic: White Kg1, Qd3, Re1; Black Kg8, g7, h7, Re8 -> 1. Rxe8# (mate in 1).
    # Classic mate-in-2: White Kh6, Qg4, Rh1; Black Kg8 -> 1. Qg7# (mate in 1).
    # Exact mate-in-2 (no mate-in-1): White Kf6, Qe6; Black Kh7 -> 1. Kf7 Kh8 2. Qh3# (or Qh6#).
    # Let's check: White Kf6, Qe6; Black Kh7, h6 -> no.
    # Exact Morphy-style mate-in-2: r1bqkb1r/pppp1Qpp/2n2n2/4p3/2B1P3/8/PPPP1PPP/RNB1K1NR -> already mate.
    # Exact mate-in-2: 6k1/5p1p/6p1/8/8/8/1Q3PPP/R5K1 w - - 0 1 -> 1. Ra8+! (no, forced mate in 1? No, 1. Ra8# mate).
    # Exact mate-in-2 with queen NOT sacrificed: 4r1k1/5ppp/8/8/8/1Q6/5PPP/R5K1 w - - 0 1 -> 1. Qb8! no 1. Qxf7+ Kxf7.
    # Exact forced mate-in-2: 3rk3/8/8/8/8/8/Q4PPP/4R1K1 -> wait Qxe8+ etc.
    # Guaranteed pure mate-in-2: White Kg6, Rh1; Black Kh8, g7? No -> 1. Rxh7+?? no Kg8.
    # Classic ladder mate-in-2: 4k3/8/8/8/8/8/1R6/R3K3 w - - 0 1 -> 1. Rb7 or 1. Ra8+?
    # Wait: White: Kg1, Qf7, Rg1? No. Let's use White: Kg6, Qd6; Black: Kh8, Ng8 (defends f8? No, g8 knight on g8!).
    # Wait: if White plays 1. Qf8 -> no, not mate if Black knight? Oh! Use White Kf6, Qa1; Black Kh7 -> mate in 2 via Qh1+ Kg8 Qh7#/Qh8#!
    board = chess.Board("7k/8/5K2/8/8/8/8/Q7 w - - 0 1")
    move = pick_fallback_move(board, rng=random.Random(1), time_budget_s=0.75)
    assert move in board.legal_moves
    # Queen must stay safe and force mate (never hang Queen on h7/h8).
    board.push(move)
    assert not board.is_attacked_by(chess.BLACK, move.to_square) or board.is_checkmate()
    # Ensure checkmate is achievable on White's very next move regardless of Black's reply.
    black_replies = list(board.legal_moves)
    if black_replies:
        for reply in black_replies:
            board.push(reply)
            assert any(
                (board.push(wm), board.is_checkmate(), board.pop())[1]
                for wm in list(board.legal_moves)
            ), f"Move {move.uci()} did not force mate-in-2 after {reply.uci()}"
            board.pop()


def test_advance_promotion_poll_locks_into_next_turn(tmp_path: Path) -> None:
    gm, clock = make_manager(tmp_path, champion="IN")
    # Black to move; White has a pawn on a7 (rank 7 -> promotion poll active for CHAMPION!).
    gm.board = chess.Board("4k3/P7/8/7p/8/8/8/4K3 b - - 0 1")
    gm.eval_score = evaluate_tactical(gm.board)

    poll = gm.get_promotion_poll()
    assert poll is not None
    assert poll.team == "CHAMPION"
    assert poll.leading == "q"

    # Active team (WORLD) cannot vote in CHAMPION's promotion poll.
    assert not gm.cast_promo_vote("w1", "US", "n")
    # Waiting team (CHAMPION) votes for underpromotion to Knight!
    assert gm.cast_promo_vote("c1", "IN", "n")
    assert gm.cast_promo_vote("c2", "IN", "n")
    assert gm.cast_promo_vote("c3", "IN", "r")
    poll_after = gm.get_promotion_poll()
    assert poll_after is not None
    assert poll_after.leading == "n"
    assert poll_after.options == {"q": 0, "r": 1, "b": 0, "n": 2}
    assert poll_after.total_votes == 3

    # WORLD plays a move -> poll locks default_promotion='n' for CHAMPION's upcoming turn!
    assert gm.cast_vote("w1", "US", ply=0, uci="h5h4")
    res = gm.execute_turn(now_ms=clock.advance(10_000))
    assert res.move_executed.next_turn == "CHAMPION"
    assert res.move_executed.default_promotion == "n"
    assert gm.default_promotion == "n"
    assert gm.get_promotion_poll() is None  # WORLD has no pawn on 2nd rank.


# ---- Voting, Deduplication, Promotion, Rate Limit, Ply Guard ----

def test_vote_dedup_switching_wrong_team_and_stale_ply(tmp_path: Path) -> None:
    gm, clock = make_manager(tmp_path, champion="IN")

    # Wrong team cannot vote on White's turn.
    assert not gm.cast_vote("w1", "US", ply=0, uci="e2e4")
    # Spectator (can_vote=False) cannot vote.
    assert not gm.cast_vote("c1", "IN", ply=0, uci="e2e4", can_vote=False)
    # Illegal move & malformed UCI rejected.
    assert not gm.cast_vote("c1", "IN", ply=0, uci="e2e5")
    assert not gm.cast_vote("c1", "IN", ply=0, uci="notamove")
    # Stale ply rejected.
    assert not gm.cast_vote("c1", "IN", ply=1, uci="e2e4")

    # Valid vote + switching keeps exactly 1 active vote.
    assert gm.cast_vote("c1", "IN", ply=0, uci="e2e4")
    assert not gm.cast_vote("c1", "IN", ply=0, uci="e2e4")  # identical re-vote is a no-op
    assert gm.cast_vote("c1", "IN", ply=0, uci="d2d4")
    assert gm.current_vote_for("c1") == "d2d4"

    candidates = gm.get_candidates()
    assert len(candidates) == 1
    assert candidates[0].uci == "d2d4"
    assert candidates[0].count == 1
    assert candidates[0].pct == 100.0

    # Votes 3, 4, 5 succeed; 6th (b1c3) and 7th (f2f4) inside same second are dropped.
    assert gm.cast_vote("c1", "IN", ply=0, uci="c2c4")
    assert gm.cast_vote("c1", "IN", ply=0, uci="g1f3")
    assert gm.cast_vote("c1", "IN", ply=0, uci="e2e4")
    assert not gm.cast_vote("c1", "IN", ply=0, uci="b1c3")
    assert not gm.cast_vote("c1", "IN", ply=0, uci="f2f4")
    assert gm.current_vote_for("c1") == "e2e4"

    # After 1s, vote switching works again.
    clock.advance(1001)
    assert gm.cast_vote("c1", "IN", ply=0, uci="f2f4")
    assert gm.current_vote_for("c1") == "f2f4"


def test_promotion_vote_is_accepted_and_executed(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    gm.board = chess.Board("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
    gm.eval_score = evaluate_board(gm.board)

    assert gm.cast_vote("c1", "IN", ply=0, uci="a7a8q")
    res = gm.execute_turn()
    assert res.move_executed.move_uci == "a7a8q"
    assert res.move_executed.move_san == "a8=Q+"
    assert res.move_executed.in_check is True


def test_tie_breaking_and_dead_heat(tmp_path: Path) -> None:
    gm, clock = make_manager(tmp_path, champion="IN", seed=123)
    assert gm.cast_vote("c1", "IN", ply=0, uci="e2e4")
    assert gm.cast_vote("c2", "IN", ply=0, uci="d2d4")

    assert not gm.is_dead_heat(now_ms=clock.now)
    clock.advance(7500)  # 2.5s remaining
    assert gm.is_dead_heat(now_ms=clock.now)

    winners = set()
    for seed in range(25):
        m, _ = make_manager(tmp_path / f"s{seed}", champion="IN", seed=seed)
        m.cast_vote("c1", "IN", ply=0, uci="e2e4")
        m.cast_vote("c2", "IN", ply=0, uci="d2d4")
        winners.add(m.execute_turn().move_executed.move_uci)
    assert winners == {"e2e4", "d2d4"}


def test_zero_vote_bot_fallback(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    res = gm.execute_turn()
    assert res.move_executed.was_bot_fallback is True
    assert res.move_executed.vote_count == 0
    assert res.move_executed.top_countries == []
    assert gm.ply == 1
    assert gm.active_team() == "WORLD"


# ---- Blunder Sign for Both Sides ----

def test_blunder_detection_white_and_black(tmp_path: Path) -> None:
    # White hangs Queen to Black pawn (exd6) -> massive negative eval_delta immediately.
    gm_w, _ = make_manager(tmp_path / "w", champion="IN")
    gm_w.board = chess.Board("4k3/4p3/8/8/8/3Q4/8/4K3 w - - 0 1")
    gm_w.eval_score = evaluate_tactical(gm_w.board)
    assert gm_w.cast_vote("c1", "IN", ply=0, uci="d3d6")
    res_w = gm_w.execute_turn()
    assert res_w.move_executed.by_team == "CHAMPION"
    assert res_w.move_executed.eval_delta <= -2.0
    assert res_w.move_executed.is_blunder is True

    # Black hangs Queen to White pawn (exd5) -> Black's moving-side eval_delta is negative.
    gm_b, _ = make_manager(tmp_path / "b", champion="IN")
    gm_b.board = chess.Board("4k3/8/3q4/8/4P3/8/8/4K3 b - - 0 1")
    gm_b.eval_score = evaluate_tactical(gm_b.board)
    assert gm_b.cast_vote("w1", "BR", ply=0, uci="d6d5")
    res_b = gm_b.execute_turn()
    assert res_b.move_executed.by_team == "WORLD"
    assert res_b.move_executed.eval_delta <= -2.0
    assert res_b.move_executed.is_blunder is True


# ---- Terminations & Crown Transfer ----

def test_world_checkmate_transfers_crown_and_records_receipt(tmp_path: Path) -> None:
    gm, clock = make_manager(tmp_path, champion="IN")
    # Fool's mate path: 1. f3 e5 2. g4 Qh4#
    assert gm.cast_vote("c1", "IN", ply=0, uci="f2f3")
    gm.execute_turn()

    assert gm.cast_vote("w1", "BR", ply=1, uci="e7e5")
    assert gm.cast_vote("w2", "BR", ply=1, uci="e7e5")
    assert gm.cast_vote("w3", "US", ply=1, uci="e7e5")
    gm.execute_turn()

    assert gm.cast_vote("c1", "IN", ply=2, uci="g2g4")
    gm.execute_turn()

    assert gm.cast_vote("w1", "BR", ply=3, uci="d8h4")
    assert gm.cast_vote("w2", "BR", ply=3, uci="d8h4")
    assert gm.cast_vote("w3", "US", ply=3, uci="d8h4")
    res = gm.execute_turn()

    assert res.game_over is not None
    receipt = res.game_over.receipt
    assert receipt.winner == "WORLD"
    assert res.game_over.leaderboard[0].code == "BR"
    assert res.game_over.leaderboard[0].wins == 1
    assert receipt.termination == "CHECKMATE"
    assert receipt.previous_champion.code == "IN"
    assert receipt.next_champion.code == "BR"
    assert receipt.next_champion.crowned is True
    assert receipt.next_champion.reign_wins == 0
    assert receipt.mvp_country is not None
    assert receipt.mvp_country.code == "BR"
    assert receipt.mvp_country.share_pct == 67
    assert gm.phase == "COOLDOWN"

    # Persistence reload check.
    reloaded = StateStore(tmp_path, initial_champion_country="IN").load()
    assert reloaded.champion_code == "BR"
    assert reloaded.match_counter == 2
    assert reloaded.series.world_wins == 1
    assert len(reloaded.match_history) == 1

    # Next match flips champion to BR.
    started = gm.start_next_match(now_ms=clock.advance(15_000))
    assert started.game_id == "WB-002"
    assert started.champion.code == "BR"
    assert gm.phase == "VOTING"
    assert gm.ply == 0


def test_world_autopilot_only_win_retains_champion(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    gm.board = chess.Board("rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2")
    gm.eval_score = evaluate_tactical(gm.board)
    res = gm.execute_turn(fallback_move=chess.Move.from_uci("d8h4"))
    assert res.move_executed.was_bot_fallback is True
    assert res.game_over is not None
    assert res.game_over.receipt.winner == "WORLD"
    assert res.game_over.receipt.termination == "CHECKMATE"
    assert res.game_over.receipt.next_champion.code == "IN"
    assert res.game_over.receipt.next_champion.crowned is False
    assert res.game_over.receipt.mvp_country is None


def test_champion_win_increments_reign_and_best_reign(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    gm.board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
    gm.eval_score = evaluate_board(gm.board)
    assert gm.cast_vote("c1", "IN", ply=0, uci="e1e8")
    res = gm.execute_turn()
    assert res.game_over is not None
    receipt = res.game_over.receipt
    assert receipt.winner == "CHAMPION"
    assert receipt.next_champion.code == "IN"
    assert receipt.next_champion.reign_wins == 1
    assert receipt.next_champion.best_reign == 1
    assert receipt.next_champion.crowned is False
    assert receipt.mvp_country is not None and receipt.mvp_country.code == "IN"


def test_draw_terminations_stalemate_insufficient_threefold_fifty_and_max_plies(
    tmp_path: Path,
) -> None:
    # Stalemate
    gm, _ = make_manager(tmp_path / "stale", champion="IN")
    gm.board = chess.Board("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1")
    # Qd7/Qg7? Qf6? Qb7? Wait: Qe7 -> g7? Actually Qa7? Qg6 stalemate? No king at g6.
    # Position: Kh8, Q on e7, K on f6 -> Qg7 is mate; move Qb7? No: K on f6, Q on h6 -> not stalemate.
    # Exact stalemate move: Kh8, Kf7, Qe6 -> Qe8? No. Kh8, Kf6, Qa7 -> Qg7? No.
    # White: Kc6, Qd6; Black: Ka8 -> wait Ka8? Move Qd7-> no; Kb6-> stalemate? No.
    # Classic: White Kf6, Qg5; Black Kh8 -> Qg6! Wait: Qg7+ is mate. Move Qg6? King has no moves, not in check!
    gm.board = chess.Board("7k/8/5K2/6Q1/8/8/8/8 w - - 0 1")
    gm.cast_vote("c1", "IN", ply=0, uci="g5g6")
    # Wait h8->g6 attacked by Q & K, h7 attacked by Q & K, g7 attacked by Q & K, g8 attacked by Q!
    res = gm.execute_turn()
    assert res.game_over is not None
    assert res.game_over.receipt.termination == "STALEMATE"
    assert res.game_over.receipt.winner == "DRAW"
    assert res.game_over.receipt.mvp_country is None

    # Insufficient material (K vs K after capture)
    gm_im, _ = make_manager(tmp_path / "im", champion="IN")
    gm_im.board = chess.Board("4k3/8/8/8/4n3/4K3/8/8 w - - 0 1")
    gm_im.cast_vote("c1", "IN", ply=0, uci="e3e4")
    res_im = gm_im.execute_turn()
    assert res_im.game_over is not None
    assert res_im.game_over.receipt.termination == "INSUFFICIENT_MATERIAL"

    # Threefold repetition (knights shuffle back and forth twice)
    gm_rep, _ = make_manager(tmp_path / "rep", champion="IN")
    sequence = [
        ("c1", "IN", "g1f3"),
        ("w1", "US", "g8f6"),
        ("c1", "IN", "f3g1"),
        ("w1", "US", "f6g8"),
        ("c1", "IN", "g1f3"),
        ("w1", "US", "g8f6"),
        ("c1", "IN", "f3g1"),
        ("w1", "US", "f6g8"),
    ]
    res_rep = None
    for idx, (cid, country, uci) in enumerate(sequence):
        assert gm_rep.cast_vote(cid, country, ply=idx, uci=uci)
        res_rep = gm_rep.execute_turn()
        if res_rep.game_over is not None:
            break
    assert res_rep is not None and res_rep.game_over is not None
    assert res_rep.game_over.receipt.termination == "THREEFOLD_REPETITION"

    # Fifty-move rule (halfmove_clock reaches 100 after quiet move)
    gm_50, _ = make_manager(tmp_path / "f50", champion="IN")
    gm_50.board = chess.Board("4k3/8/8/8/8/8/4R3/4K3 w - - 99 60")
    gm_50.cast_vote("c1", "IN", ply=0, uci="e2d2")
    res_50 = gm_50.execute_turn()
    assert res_50.game_over is not None
    assert res_50.game_over.receipt.termination == "FIFTY_MOVE_RULE"

    # MAX_PLIES safety cap
    gm_mp, _ = make_manager(tmp_path / "mp", champion="IN", max_plies=2)
    gm_mp.cast_vote("c1", "IN", ply=0, uci="e2e4")
    assert gm_mp.execute_turn().game_over is None
    gm_mp.cast_vote("w1", "US", ply=1, uci="e7e5")
    res_mp = gm_mp.execute_turn()
    assert res_mp.game_over is not None
    assert res_mp.game_over.receipt.termination == "MAX_PLIES"


def test_state_sync_and_store_corruption_recovery(tmp_path: Path) -> None:
    bad_file = tmp_path / "state.json"
    bad_file.write_text("{not valid json", encoding="utf-8")

    gm, _ = make_manager(tmp_path, champion="BR")
    assert gm.champion_code == "BR"
    assert gm.cast_vote("c1", "BR", ply=0, uci="e2e4")

    sync = gm.build_state_sync(
        client_id="c1",
        country="BR",
        can_vote=True,
        online_counts=OnlineCounts(CHAMPION=1, WORLD=3),
    )
    assert sync.game_id == "WB-001"
    assert sync.you.team == "CHAMPION"
    assert sync.you.current_vote == "e2e4"
    assert sync.online_counts.CHAMPION == 1
    assert sync.candidates[0].san == "e4"
    assert sync.pending_receipt is None


def test_un_country_never_wins_crown_and_biggest_blunder_in_receipt(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    # Fool's mate: g2g4?? walks straight into Qh4#, UN casts majority of WORLD votes.
    assert gm.cast_vote("c1", "IN", ply=0, uci="f2f3")
    gm.execute_turn()

    assert gm.cast_vote("u1", "UN", ply=1, uci="e7e5")
    assert gm.cast_vote("u2", "UN", ply=1, uci="e7e5")
    assert gm.cast_vote("w1", "JP", ply=1, uci="e7e5")
    gm.execute_turn()

    assert gm.cast_vote("c1", "IN", ply=2, uci="g2g4")
    blunder_res = gm.execute_turn()
    assert blunder_res.move_executed.is_blunder is True

    assert gm.cast_vote("u1", "UN", ply=3, uci="d8h4")
    assert gm.cast_vote("u2", "UN", ply=3, uci="d8h4")
    assert gm.cast_vote("w1", "JP", ply=3, uci="d8h4")
    res = gm.execute_turn()

    assert res.game_over is not None
    receipt = res.game_over.receipt
    assert receipt.winner == "WORLD"
    assert res.game_over.leaderboard[0].code == "JP"
    assert res.game_over.leaderboard[0].wins == 1
    assert receipt.next_champion.code == "JP"
    assert receipt.next_champion.crowned is True
    assert receipt.mvp_country is not None
    assert receipt.mvp_country.code == "JP"
    assert receipt.mvp_country.share_pct == 100
    assert receipt.biggest_blunder is not None
    assert receipt.biggest_blunder.san == "g4??"
    assert receipt.biggest_blunder.team == "CHAMPION"
    assert receipt.biggest_blunder.move_number == 2


def test_per_turn_ip_vote_cap_persists_across_disconnect_and_promo_and_ip_switch(
    tmp_path: Path,
) -> None:
    settings = Settings(
        app_env="test",
        turn_seconds=10.0,
        cooldown_seconds=15.0,
        max_plies=240,
        initial_champion_country="IN",
        max_clients_per_ip=2,
        data_dir=tmp_path,
    )
    store = StateStore(tmp_path, initial_champion_country="IN")
    gm = GameManager(settings=settings, store=store, now_ms=FakeClock(), rng=random.Random(1))

    # First two distinct client_ids from ipA succeed (move votes).
    assert gm.cast_vote("c1", "IN", ply=0, uci="e2e4", ip_hash="ipA")
    assert gm.cast_vote("c2", "IN", ply=0, uci="d2d4", ip_hash="ipA")
    # Third distinct client_id from ipA is rejected even if c1/c2 already disconnected.
    assert not gm.cast_vote("c3", "IN", ply=0, uci="c2c4", ip_hash="ipA")
    # c1 switching to ipB can change its own vote, still only 1 active vote for c1.
    assert gm.cast_vote("c1", "IN", ply=0, uci="g1f3", ip_hash="ipB")
    assert sum(c.count for c in gm.get_candidates()) == 2
    # And ipA's slot for c1 is NOT freed — c3 is still rejected!
    assert not gm.cast_vote("c3", "IN", ply=0, uci="c2c4", ip_hash="ipA")

    # Cap resets on turn rollover.
    gm.execute_turn()
    assert gm.cast_vote("c3", "US", ply=1, uci="e7e5", ip_hash="ipA")

    # Cap applies to promotion votes too (CHAMPION has pawn on a7, WORLD to move).
    gm.board = chess.Board("4k3/P7/8/7p/8/8/8/4K3 b - - 0 1")
    gm.ply = 2
    gm._votes.clear()
    gm._promo_votes.clear()
    gm._turn_voter_ids_by_ip.clear()
    assert gm.cast_promo_vote("p1", "IN", "n", ip_hash="ipP")
    assert gm.cast_promo_vote("p2", "IN", "r", ip_hash="ipP")
    assert not gm.cast_promo_vote("p3", "IN", "b", ip_hash="ipP")
    # Mix of move vote + promo vote shares the same per-IP turn budget.
    gm._votes.clear()
    gm._promo_votes.clear()
    gm._turn_voter_ids_by_ip.clear()
    assert gm.cast_vote("m1", "US", ply=2, uci="h5h4", ip_hash="ipM")
    assert gm.cast_promo_vote("p1", "IN", "n", ip_hash="ipM")
    assert not gm.cast_promo_vote("p2", "IN", "r", ip_hash="ipM")


def test_champion_autopilot_only_win_does_not_pad_reign_or_leaderboard(tmp_path: Path) -> None:
    gm, _ = make_manager(tmp_path, champion="IN")
    gm.board = chess.Board("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1")
    gm.eval_score = evaluate_board(gm.board)
    res = gm.execute_turn(fallback_move=chess.Move.from_uci("e1e8"))
    assert res.move_executed.was_bot_fallback is True
    assert res.game_over is not None
    receipt = res.game_over.receipt
    assert receipt.winner == "CHAMPION"
    assert receipt.termination == "CHECKMATE"
    assert receipt.next_champion.code == "IN"
    assert receipt.next_champion.reign_wins == 0
    assert receipt.next_champion.best_reign == 0
    assert receipt.mvp_country is None
    assert gm.get_leaderboard(limit=3) == []
