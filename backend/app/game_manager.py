from __future__ import annotations

import random
import time
from collections import Counter, deque
from collections.abc import Callable
from dataclasses import dataclass

import chess

from app.chess_eval import evaluate_tactical, pick_fallback_move
from app.config import Settings
from app.geo import UNKNOWN_COUNTRY, country_name, normalize_country_code, team_for_country
from app.models import (
    BlunderInfo,
    CandidateMove,
    ChampionInfo,
    ClientInfo,
    GameOverMessage,
    LeaderboardEntry,
    MatchReceipt,
    MatchStartedMessage,
    MoveExecutedMessage,
    MoveRecord,
    MvpCountry,
    NextChampionInfo,
    OnlineCounts,
    Phase,
    PreviousChampionInfo,
    PromoPiece,
    PromotionPoll,
    StateSyncMessage,
    Team,
    Termination,
    TickerEntry,
    VoteTickMessage,
    Winner,
)
from app.store import PersistedState, StateStore

BLUNDER_THRESHOLD = -2.0
MAX_CANDIDATES = 5
MAX_TOP_COUNTRIES = 3
MAX_TICKER_ENTRIES = 4
DEAD_HEAT_WINDOW_MS = 3000


def _default_now_ms() -> int:
    return int(time.time() * 1000)


@dataclass(frozen=True)
class TurnResolution:
    move_executed: MoveExecutedMessage
    game_over: GameOverMessage | None = None


@dataclass
class _VoteRecord:
    uci: str
    san: str
    country: str


class GameManager:
    """Authoritative in-memory state machine for King of the Hill Democracy Chess."""

    def __init__(
        self,
        settings: Settings,
        store: StateStore | None = None,
        now_ms: Callable[[], int] = _default_now_ms,
        rng: random.Random | None = None,
    ) -> None:
        self.settings = settings
        self.store = store if store is not None else StateStore(
            settings.data_dir,
            initial_champion_country=settings.initial_champion_country,
        )
        self._now_ms = now_ms
        self._rng = rng if rng is not None else random.Random()

        self.state: PersistedState = self.store.load()
        self.match_number: int = self.state.match_counter
        self.game_id: str = self._format_game_id(self.match_number)

        self.board: chess.Board = chess.Board()
        self.phase: Phase = "VOTING"
        self.ply: int = 0
        self.eval_score: float = evaluate_tactical(self.board)

        self._votes: dict[str, _VoteRecord] = {}
        self._promo_votes: dict[str, PromoPiece] = {}
        # Tracks every distinct client_id that cast a move or promo vote per IP hash this turn
        # (including clients that disconnected after voting) so IP rotation can't bypass the cap.
        self._turn_voter_ids_by_ip: dict[str, set[str]] = {}
        self.default_promotion: PromoPiece = "q"
        self._vote_timestamps: dict[str, deque[int]] = {}
        self._ticker: deque[TickerEntry] = deque(maxlen=MAX_TICKER_ENTRIES)
        self.move_history: list[MoveRecord] = []
        self.last_move: MoveRecord | None = None
        self.pending_receipt: MatchReceipt | None = None

        self._biggest_blunder: BlunderInfo | None = None
        self._biggest_blunder_delta: float = 0.0
        self._world_winning_votes: Counter[str] = Counter()
        self._world_total_votes: Counter[str] = Counter()
        self._champion_winning_votes: int = 0

        self.dev_sim_enabled: bool = False
        self.votes_dirty: bool = False

        now = self._now_ms()
        self.turn_ends_at_ms: int = now + self.settings.turn_duration_ms
        self._last_broadcast_ms: int = 0

    @staticmethod
    def _format_game_id(match_number: int) -> str:
        return f"WB-{match_number:03d}"

    @property
    def champion_code(self) -> str:
        return self.state.champion_code

    @property
    def has_votes(self) -> bool:
        return bool(self._votes)

    def set_dev_sim(self, enabled: bool) -> None:
        if self.dev_sim_enabled != enabled:
            self.dev_sim_enabled = enabled
            self.votes_dirty = True

    def champion_info(self) -> ChampionInfo:
        code = self.state.champion_code
        return ChampionInfo(
            code=code,
            name=country_name(code),
            reign_wins=self.state.reign_wins,
            best_reign=self.state.best_reign,
        )

    def get_leaderboard(self, limit: int = 3) -> list[LeaderboardEntry]:
        ranked = [
            (code, wins)
            for code, wins in self.state.country_titles.items()
            if wins > 0 and normalize_country_code(code) != UNKNOWN_COUNTRY
        ]
        ranked.sort(key=lambda item: (-item[1], item[0]))
        return [
            LeaderboardEntry(code=code, name=country_name(code), wins=wins)
            for code, wins in ranked[:limit]
        ]

    def active_team(self) -> Team:
        return "CHAMPION" if self.board.turn == chess.WHITE else "WORLD"

    def waiting_team(self) -> Team:
        return "WORLD" if self.board.turn == chess.WHITE else "CHAMPION"

    def has_pawn_on_7th(self, team: Team) -> bool:
        """True when team has at least one pawn one rank away from promotion."""
        color = chess.WHITE if team == "CHAMPION" else chess.BLACK
        target_rank = 6 if color == chess.WHITE else 1
        return any(chess.square_rank(sq) == target_rank for sq in self.board.pieces(chess.PAWN, color))

    def get_promotion_poll(self) -> PromotionPoll | None:
        if self.phase != "VOTING":
            return None
        w_team = self.waiting_team()
        if not self.has_pawn_on_7th(w_team):
            return None
        counts: dict[PromoPiece, int] = {"q": 0, "r": 0, "b": 0, "n": 0}
        for piece in self._promo_votes.values():
            counts[piece] += 1
        order: tuple[PromoPiece, ...] = ("q", "r", "b", "n")
        leading: PromoPiece = max(order, key=lambda p: (counts[p], -order.index(p)))
        return PromotionPoll(
            team=w_team,
            options=counts,
            leading=leading,
            total_votes=sum(counts.values()),
        )

    def current_promo_vote_for(self, client_id: str) -> PromoPiece | None:
        return self._promo_votes.get(client_id)

    def _allow_ip_turn_vote(self, client_id: str, ip_hash: str | None) -> bool:
        if not ip_hash:
            return True
        voters = self._turn_voter_ids_by_ip.get(ip_hash)
        if voters is None:
            voters = set()
            self._turn_voter_ids_by_ip[ip_hash] = voters
        if client_id in voters:
            return True
        if len(voters) >= self.settings.max_clients_per_ip:
            return False
        voters.add(client_id)
        return True

    def cast_promo_vote(
        self,
        client_id: str,
        country: str,
        piece: PromoPiece,
        can_vote: bool = True,
        now_ms: int | None = None,
        ip_hash: str | None = None,
    ) -> bool:
        """Allow waiting team to vote in advance for their next pawn promotion piece."""
        if self.phase != "VOTING" or not can_vote:
            return False
        w_team = self.waiting_team()
        if not self.has_pawn_on_7th(w_team):
            return False
        normalized_country = normalize_country_code(country)
        if team_for_country(normalized_country, self.champion_code) != w_team:
            return False
        if piece not in ("q", "r", "b", "n"):
            return False
        if self._promo_votes.get(client_id) == piece:
            return False
        ts = self._now_ms() if now_ms is None else now_ms
        if self._is_rate_limited(client_id, ts):
            return False
        if not self._allow_ip_turn_vote(client_id, ip_hash):
            return False
        self._promo_votes[client_id] = piece
        self.votes_dirty = True
        return True

    def current_vote_for(self, client_id: str) -> str | None:
        rec = self._votes.get(client_id)
        return rec.uci if rec is not None else None

    def _is_rate_limited(self, client_id: str, now_ms: int) -> bool:
        window = self._vote_timestamps.get(client_id)
        if window is None:
            window = deque()
            self._vote_timestamps[client_id] = window
        cutoff = now_ms - 1000
        while window and window[0] <= cutoff:
            window.popleft()
        if len(window) >= self.settings.vote_rate_limit_per_sec:
            return True
        window.append(now_ms)
        return False

    def cast_vote(
        self,
        client_id: str,
        country: str,
        ply: int,
        uci: str,
        can_vote: bool = True,
        now_ms: int | None = None,
        ip_hash: str | None = None,
    ) -> bool:
        """Record or update a client's active vote. Returns True if state changed."""
        if self.phase != "VOTING":
            return False
        if not can_vote:
            return False
        if ply != self.ply:
            return False

        normalized_country = normalize_country_code(country)
        if team_for_country(normalized_country, self.champion_code) != self.active_team():
            return False

        clean_uci = uci.strip().lower()
        try:
            move = chess.Move.from_uci(clean_uci)
        except ValueError:
            return False
        if move not in self.board.legal_moves:
            return False

        existing = self._votes.get(client_id)
        if existing is not None and existing.uci == clean_uci:
            return False

        ts = self._now_ms() if now_ms is None else now_ms
        if self._is_rate_limited(client_id, ts):
            return False
        if not self._allow_ip_turn_vote(client_id, ip_hash):
            return False

        san = self.board.san(move)
        self._votes[client_id] = _VoteRecord(uci=clean_uci, san=san, country=normalized_country)
        self._ticker.append(TickerEntry(country=normalized_country, san=san, ts_ms=ts))
        self.votes_dirty = True
        return True

    def _tally_votes(
        self,
    ) -> tuple[list[CandidateMove], int, dict[str, list[_VoteRecord]]]:
        by_uci: dict[str, list[_VoteRecord]] = {}
        for rec in self._votes.values():
            by_uci.setdefault(rec.uci, []).append(rec)

        total = len(self._votes)
        if total == 0:
            return [], 0, by_uci

        candidates: list[CandidateMove] = []
        for uci, records in by_uci.items():
            count = len(records)
            country_counts = Counter(r.country for r in records)
            top_countries = [
                code
                for code, _ in sorted(country_counts.items(), key=lambda item: (-item[1], item[0]))
            ][:MAX_TOP_COUNTRIES]
            candidates.append(
                CandidateMove(
                    uci=uci,
                    san=records[0].san,
                    count=count,
                    pct=round((count / total) * 100.0, 1),
                    top_countries=top_countries,
                )
            )

        candidates.sort(key=lambda c: (-c.count, c.uci))
        return candidates[:MAX_CANDIDATES], total, by_uci

    def get_candidates(self) -> list[CandidateMove]:
        candidates, _, _ = self._tally_votes()
        return candidates

    def is_dead_heat(self, now_ms: int | None = None, candidates: list[CandidateMove] | None = None) -> bool:
        if self.phase != "VOTING":
            return False
        ts = self._now_ms() if now_ms is None else now_ms
        remaining = self.turn_ends_at_ms - ts
        if remaining > DEAD_HEAT_WINDOW_MS or remaining < 0:
            return False
        top = self.get_candidates() if candidates is None else candidates
        if len(top) < 2:
            return False
        return (top[0].count - top[1].count) <= 1

    def _detect_termination(self) -> tuple[Winner, Termination] | None:
        if self.board.is_checkmate():
            # Board turn has already flipped to the mated side.
            winner: Winner = "WORLD" if self.board.turn == chess.WHITE else "CHAMPION"
            return winner, "CHECKMATE"
        if self.board.is_stalemate():
            return "DRAW", "STALEMATE"
        if self.board.is_insufficient_material():
            return "DRAW", "INSUFFICIENT_MATERIAL"
        if self.board.is_repetition(3) or self.board.can_claim_threefold_repetition():
            return "DRAW", "THREEFOLD_REPETITION"
        if self.board.is_fifty_moves() or self.board.can_claim_fifty_moves():
            return "DRAW", "FIFTY_MOVE_RULE"
        if self.ply >= self.settings.max_plies:
            return "DRAW", "MAX_PLIES"
        return None

    def _finalize_match(
        self,
        winner: Winner,
        termination: Termination,
        ts: int,
    ) -> GameOverMessage:
        prev_champ = PreviousChampionInfo(
            code=self.state.champion_code,
            name=country_name(self.state.champion_code),
            reign_wins=self.state.reign_wins,
        )
        new_series = self.state.series.model_copy()
        new_series.total_matches += 1
        new_titles = dict(self.state.country_titles)

        next_champ_code = self.state.champion_code
        next_reign = self.state.reign_wins
        next_best = self.state.best_reign
        crowned = False
        mvp: MvpCountry | None = None

        if winner == "CHAMPION":
            new_series.champion_defenses += 1
            # Only credit human-voted Champion wins (ignore bot-only Auto-Pilot victories).
            if self._champion_winning_votes > 0:
                next_reign += 1
                next_best = max(next_best, next_reign)
                new_titles[next_champ_code] = new_titles.get(next_champ_code, 0) + 1
                mvp = MvpCountry(
                    code=next_champ_code,
                    name=country_name(next_champ_code),
                    share_pct=100,
                )
        elif winner == "WORLD":
            new_series.world_wins += 1
            if self._world_winning_votes:
                top_votes = max(self._world_winning_votes.values())
                top_countries = [
                    code
                    for code, count in self._world_winning_votes.items()
                    if count == top_votes
                ]
                if len(top_countries) > 1:
                    best_total = max(self._world_total_votes[c] for c in top_countries)
                    top_countries = [
                        c for c in top_countries if self._world_total_votes[c] == best_total
                    ]
                chosen = (
                    top_countries[0]
                    if len(top_countries) == 1
                    else self._rng.choice(sorted(top_countries))
                )
                total_eligible_winning = sum(self._world_winning_votes.values())
                share_pct = int(round((top_votes / total_eligible_winning) * 100))
                mvp = MvpCountry(
                    code=chosen,
                    name=country_name(chosen),
                    share_pct=share_pct,
                )
                next_champ_code = chosen
                next_reign = 0
                crowned = True
                new_titles[chosen] = new_titles.get(chosen, 0) + 1
        else:
            new_series.draws += 1

        receipt = MatchReceipt(
            game_id=self.game_id,
            winner=winner,
            termination=termination,
            total_moves=(self.ply + 1) // 2,
            final_fen=self.board.fen(),
            previous_champion=prev_champ,
            next_champion=NextChampionInfo(
                code=next_champ_code,
                name=country_name(next_champ_code),
                reign_wins=next_reign,
                best_reign=next_best,
                crowned=crowned,
            ),
            mvp_country=mvp,
            biggest_blunder=self._biggest_blunder,
        )

        self.state = PersistedState(
            match_counter=self.match_number + 1,
            champion_code=next_champ_code,
            reign_wins=next_reign,
            best_reign=next_best,
            series=new_series,
            country_titles=new_titles,
            match_history=[*self.state.match_history, receipt],
        )
        self.store.save(self.state)

        self.phase = "COOLDOWN"
        self.pending_receipt = receipt
        self.turn_ends_at_ms = ts + self.settings.cooldown_duration_ms
        self._votes.clear()
        self._vote_timestamps.clear()
        self.votes_dirty = False

        return GameOverMessage(
            server_now_ms=ts,
            turn_ends_at_ms=self.turn_ends_at_ms,
            receipt=receipt,
            series=new_series,
            leaderboard=self.get_leaderboard(limit=3),
        )

    def execute_turn(
        self,
        now_ms: int | None = None,
        fallback_move: chess.Move | None = None,
    ) -> TurnResolution:
        """Resolve the current turn, execute the winning move (or fallback), and detect game over."""
        if self.phase != "VOTING":
            raise RuntimeError("Cannot execute turn outside VOTING phase.")

        ts = self._now_ms() if now_ms is None else now_ms
        by_team = self.active_team()
        moving_is_white = self.board.turn == chess.WHITE

        _, total_votes, by_uci = self._tally_votes()
        was_bot_fallback = False
        vote_count = 0
        top_countries: list[str] = []

        if total_votes == 0:
            was_bot_fallback = True
            chosen_move = (
                fallback_move
                if fallback_move is not None and fallback_move in self.board.legal_moves
                else pick_fallback_move(self.board, rng=self._rng)
            )
            chosen_uci = chosen_move.uci()
        else:
            max_count = max(len(records) for records in by_uci.values())
            tied_ucis = sorted(uci for uci, records in by_uci.items() if len(records) == max_count)
            chosen_uci = tied_ucis[0] if len(tied_ucis) == 1 else self._rng.choice(tied_ucis)
            chosen_move = chess.Move.from_uci(chosen_uci)
            winning_records = by_uci[chosen_uci]
            vote_count = len(winning_records)

            country_counts = Counter(r.country for r in winning_records)
            top_countries = [
                code
                for code, _ in sorted(country_counts.items(), key=lambda item: (-item[1], item[0]))
            ][:MAX_TOP_COUNTRIES]

            if by_team == "CHAMPION":
                self._champion_winning_votes += vote_count
            else:
                for rec in self._votes.values():
                    if rec.country != UNKNOWN_COUNTRY:
                        self._world_total_votes[rec.country] += 1
                for rec in winning_records:
                    if rec.country != UNKNOWN_COUNTRY:
                        self._world_winning_votes[rec.country] += 1

        # Capture the waiting team's advance promotion poll BEFORE pushing the move flips the turn.
        poll_before_flip = self.get_promotion_poll()
        next_default_promo: PromoPiece = poll_before_flip.leading if poll_before_flip is not None else "q"

        eval_before = self.eval_score
        move_san = self.board.san(chosen_move)
        self.board.push(chosen_move)
        self.ply += 1
        eval_after = evaluate_tactical(self.board)
        self.eval_score = eval_after

        if moving_is_white:
            eval_delta = round(eval_after - eval_before, 2)
        else:
            eval_delta = round(eval_before - eval_after, 2)

        is_blunder = eval_delta <= BLUNDER_THRESHOLD
        if is_blunder and (
            self._biggest_blunder is None or eval_delta < self._biggest_blunder_delta
        ):
            self._biggest_blunder_delta = eval_delta
            self._biggest_blunder = BlunderInfo(
                move_number=(self.ply + 1) // 2,
                san=f"{move_san}??",
                team=by_team,
                eval_drop=eval_delta,
                votes=vote_count,
                top_countries=top_countries,
            )

        record = MoveRecord(
            ply=self.ply,
            san=move_san,
            uci=chosen_uci,
            team=by_team,
            eval_score=eval_after,
            eval_delta=eval_delta,
            is_blunder=is_blunder,
            was_bot_fallback=was_bot_fallback,
            vote_count=vote_count,
            top_countries=top_countries,
        )
        self.move_history.append(record)
        self.last_move = record

        # Clear turn votes & promo poll before next turn or cooldown.
        self._votes.clear()
        self._promo_votes.clear()
        self._turn_voter_ids_by_ip.clear()
        self.default_promotion = next_default_promo
        self._vote_timestamps.clear()
        self.votes_dirty = False

        next_turn = self.active_team()
        self.turn_ends_at_ms = ts + self.settings.turn_duration_ms
        in_check = self.board.is_check()

        move_msg = MoveExecutedMessage(
            game_id=self.game_id,
            ply=self.ply,
            fen=self.board.fen(),
            move_uci=chosen_uci,
            move_san=move_san,
            by_team=by_team,
            was_bot_fallback=was_bot_fallback,
            vote_count=vote_count,
            total_votes=total_votes,
            top_countries=top_countries,
            eval_score=eval_after,
            eval_delta=eval_delta,
            is_blunder=is_blunder,
            in_check=in_check,
            next_turn=next_turn,
            default_promotion=self.default_promotion,
            server_now_ms=ts,
            turn_ends_at_ms=self.turn_ends_at_ms,
        )

        termination = self._detect_termination()
        if termination is not None:
            winner, reason = termination
            game_over_msg = self._finalize_match(winner, reason, ts)
            return TurnResolution(move_executed=move_msg, game_over=game_over_msg)

        return TurnResolution(move_executed=move_msg, game_over=None)

    def start_next_match(self, now_ms: int | None = None) -> MatchStartedMessage:
        """Reset board state and begin the next King of the Hill match."""
        ts = self._now_ms() if now_ms is None else now_ms
        self.match_number = self.state.match_counter
        self.game_id = self._format_game_id(self.match_number)
        self.board = chess.Board()
        self.phase = "VOTING"
        self.ply = 0
        self.eval_score = evaluate_tactical(self.board)

        self._votes.clear()
        self._promo_votes.clear()
        self._turn_voter_ids_by_ip.clear()
        self.default_promotion = "q"
        self._vote_timestamps.clear()
        self._ticker.clear()
        self.move_history.clear()
        self.last_move = None
        self.pending_receipt = None
        self._biggest_blunder = None
        self._biggest_blunder_delta = 0.0
        self._world_winning_votes.clear()
        self._world_total_votes.clear()
        self._champion_winning_votes = 0
        self.votes_dirty = False

        self.turn_ends_at_ms = ts + self.settings.turn_duration_ms
        self.store.save(self.state)

        return MatchStartedMessage(
            game_id=self.game_id,
            ply=0,
            fen=self.board.fen(),
            turn=self.active_team(),
            champion=self.champion_info(),
            series=self.state.series.model_copy(),
            leaderboard=self.get_leaderboard(limit=3),
            server_now_ms=ts,
            turn_ends_at_ms=self.turn_ends_at_ms,
            eval_score=self.eval_score,
        )

    def build_vote_tick(
        self,
        online_counts: OnlineCounts,
        now_ms: int | None = None,
    ) -> VoteTickMessage:
        ts = self._now_ms() if now_ms is None else now_ms
        candidates, total, _ = self._tally_votes()
        self.votes_dirty = False
        self._last_broadcast_ms = ts
        return VoteTickMessage(
            ply=self.ply,
            server_now_ms=ts,
            turn_ends_at_ms=self.turn_ends_at_ms,
            total_votes=total,
            online_counts=online_counts,
            is_dead_heat=self.is_dead_heat(now_ms=ts, candidates=candidates),
            candidates=candidates,
            ticker=list(self._ticker),
            promotion_poll=self.get_promotion_poll(),
            default_promotion=self.default_promotion,
            dev_sim_enabled=self.dev_sim_enabled,
        )

    def build_state_sync(
        self,
        client_id: str,
        country: str,
        can_vote: bool,
        online_counts: OnlineCounts,
        now_ms: int | None = None,
    ) -> StateSyncMessage:
        ts = self._now_ms() if now_ms is None else now_ms
        normalized_country = normalize_country_code(country)
        candidates, total, _ = self._tally_votes()
        return StateSyncMessage(
            game_id=self.game_id,
            phase=self.phase,
            ply=self.ply,
            fen=self.board.fen(),
            turn=self.active_team(),
            champion=self.champion_info(),
            series=self.state.series.model_copy(),
            leaderboard=self.get_leaderboard(limit=3),
            server_now_ms=ts,
            turn_ends_at_ms=self.turn_ends_at_ms,
            eval_score=self.eval_score,
            online_counts=online_counts,
            total_votes=total,
            candidates=candidates,
            ticker=list(self._ticker),
            last_move=self.last_move,
            move_history=list(self.move_history),
            pending_receipt=self.pending_receipt if self.phase == "COOLDOWN" else None,
            promotion_poll=self.get_promotion_poll(),
            default_promotion=self.default_promotion,
            dev_sim_enabled=self.dev_sim_enabled,
            you=ClientInfo(
                client_id=client_id,
                country=normalized_country,
                country_name=country_name(normalized_country),
                team=team_for_country(normalized_country, self.champion_code),
                can_vote=can_vote,
                current_vote=self.current_vote_for(client_id),
                current_promo_vote=self.current_promo_vote_for(client_id),
            ),
        )
