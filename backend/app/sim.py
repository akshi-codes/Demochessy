from __future__ import annotations

import random

import chess

from app.chess_eval import evaluate_board
from app.game_manager import GameManager

_WORLD_POOL: tuple[str, ...] = (
    "US", "BR", "GB", "FR", "DE", "JP", "KR", "AU", "CA", "MX",
    "AR", "ES", "IT", "NL", "PL", "TR", "EG", "NG", "ZA", "ID",
    "PH", "VN", "SG", "UA", "SE", "NO", "CO", "CL", "NZ", "IN",
)


class DevCrowdSimulator:
    """Dev-only multi-country voter simulator for solo testing and demos."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng if rng is not None else random.Random()
        self._planned_ply: int | None = None
        self._top_moves: list[str] = []
        self._all_moves: list[str] = []
        self._acted_bots: set[str] = set()
        self._last_cast_ms: int = 0

    def reset_turn(self) -> None:
        self._planned_ply = None
        self._top_moves = []
        self._all_moves = []
        self._acted_bots.clear()
        self._last_cast_ms = 0

    def _plan_turn(self, gm: GameManager) -> None:
        board = gm.board.copy(stack=False)
        legal = list(board.legal_moves)
        self._all_moves = [m.uci() for m in legal]
        if not legal:
            self._top_moves = []
            self._planned_ply = gm.ply
            return

        is_white = board.turn == chess.WHITE
        scored: list[tuple[float, str]] = []
        for move in legal:
            board.push(move)
            score = evaluate_board(board)
            board.pop()
            scored.append((score if is_white else -score, move.uci()))
        scored.sort(key=lambda item: item[0], reverse=True)
        # Keep top 4 sensible moves for lively tug-of-war arrows.
        self._top_moves = [uci for _, uci in scored[:4]]
        self._planned_ply = gm.ply
        self._acted_bots.clear()

    def _bot_roster(self, gm: GameManager) -> list[tuple[str, str]]:
        if gm.active_team() == "CHAMPION":
            champ = gm.champion_code
            return [(f"sim-champ-{idx}", champ) for idx in range(18)]
        countries = [c for c in _WORLD_POOL if c != gm.champion_code]
        return [(f"sim-world-{idx}", countries[idx % len(countries)]) for idx in range(28)]

    def maybe_cast_votes(self, gm: GameManager, now_ms: int) -> int:
        """Cast a small staggered burst of simulated votes. Returns number cast."""
        if gm.phase != "VOTING":
            return 0
        if self._planned_ply != gm.ply:
            self._plan_turn(gm)
        if not self._all_moves:
            return 0
        # Leave final 0.5s calm so human last-second switches feel crisp.
        if gm.turn_ends_at_ms - now_ms < 500:
            return 0
        if now_ms - self._last_cast_ms < 250:
            return 0

        roster = self._bot_roster(gm)
        pending = [bot for bot in roster if bot[0] not in self._acted_bots]
        if not pending:
            return 0

        burst = min(len(pending), self._rng.randint(1, 3))
        chosen_bots = self._rng.sample(pending, burst)
        cast_count = 0

        for bot_id, country in chosen_bots:
            self._acted_bots.add(bot_id)
            if self._top_moves and self._rng.random() < 0.72:
                weights = [4, 3, 2, 1][: len(self._top_moves)]
                uci = self._rng.choices(self._top_moves, weights=weights, k=1)[0]
            else:
                uci = self._rng.choice(self._all_moves)
            if gm.cast_vote(
                client_id=bot_id,
                country=country,
                ply=gm.ply,
                uci=uci,
                can_vote=True,
                now_ms=now_ms,
            ):
                cast_count += 1

        if cast_count > 0:
            self._last_cast_ms = now_ms

        # Simulate waiting-team promotion poll votes when a pawn sits on the 7th rank.
        poll = gm.get_promotion_poll()
        if poll is not None and poll.total_votes < 8:
            promo_country = gm.champion_code if poll.team == "CHAMPION" else "US"
            bot_id = f"sim-promo-{poll.team.lower()}-{poll.total_votes}"
            piece = self._rng.choices(("q", "r", "b", "n"), weights=(6, 1, 1, 3), k=1)[0]
            gm.cast_promo_vote(
                client_id=bot_id,
                country=promo_country,
                piece=piece,
                can_vote=True,
                now_ms=now_ms,
            )
        return cast_count
