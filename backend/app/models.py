from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Team = Literal["CHAMPION", "WORLD"]
Phase = Literal["VOTING", "COOLDOWN"]
Winner = Literal["CHAMPION", "WORLD", "DRAW"]
PromoPiece = Literal["q", "r", "b", "n"]
Termination = Literal[
    "CHECKMATE",
    "STALEMATE",
    "INSUFFICIENT_MATERIAL",
    "THREEFOLD_REPETITION",
    "FIFTY_MOVE_RULE",
    "MAX_PLIES",
]


class ChampionInfo(BaseModel):
    code: str
    name: str
    reign_wins: int
    best_reign: int


class PreviousChampionInfo(BaseModel):
    code: str
    name: str
    reign_wins: int


class NextChampionInfo(BaseModel):
    code: str
    name: str
    reign_wins: int
    best_reign: int
    crowned: bool


class SeriesStats(BaseModel):
    total_matches: int = 0
    champion_defenses: int = 0
    world_wins: int = 0
    draws: int = 0


class LeaderboardEntry(BaseModel):
    code: str
    name: str
    wins: int


class CandidateMove(BaseModel):
    uci: str
    san: str
    count: int
    pct: float
    top_countries: list[str] = Field(default_factory=list)


class TickerEntry(BaseModel):
    country: str
    san: str
    ts_ms: int


class BlunderInfo(BaseModel):
    move_number: int
    san: str
    team: Team
    eval_drop: float
    votes: int
    top_countries: list[str] = Field(default_factory=list)


class MoveRecord(BaseModel):
    ply: int
    san: str
    uci: str
    team: Team
    eval_score: float
    eval_delta: float
    is_blunder: bool
    was_bot_fallback: bool
    vote_count: int
    top_countries: list[str] = Field(default_factory=list)


class MvpCountry(BaseModel):
    code: str
    name: str
    share_pct: int


class MatchReceipt(BaseModel):
    game_id: str
    winner: Winner
    termination: Termination
    total_moves: int
    final_fen: str
    previous_champion: PreviousChampionInfo
    next_champion: NextChampionInfo
    mvp_country: MvpCountry | None = None
    biggest_blunder: BlunderInfo | None = None


class PromotionPoll(BaseModel):
    team: Team
    options: dict[PromoPiece, int] = Field(
        default_factory=lambda: {"q": 0, "r": 0, "b": 0, "n": 0}
    )
    leading: PromoPiece = "q"
    total_votes: int = 0


class ClientInfo(BaseModel):
    client_id: str
    country: str
    country_name: str
    team: Team
    can_vote: bool
    current_vote: str | None = None
    current_promo_vote: PromoPiece | None = None


class OnlineCounts(BaseModel):
    CHAMPION: int = 0
    WORLD: int = 0


class StateSyncMessage(BaseModel):
    type: Literal["state_sync"] = "state_sync"
    game_id: str
    phase: Phase
    ply: int
    fen: str
    turn: Team
    champion: ChampionInfo
    series: SeriesStats
    leaderboard: list[LeaderboardEntry] = Field(default_factory=list)
    server_now_ms: int
    turn_ends_at_ms: int
    eval_score: float
    online_counts: OnlineCounts
    total_votes: int
    candidates: list[CandidateMove] = Field(default_factory=list)
    ticker: list[TickerEntry] = Field(default_factory=list)
    last_move: MoveRecord | None = None
    move_history: list[MoveRecord] = Field(default_factory=list)
    pending_receipt: MatchReceipt | None = None
    promotion_poll: PromotionPoll | None = None
    default_promotion: PromoPiece = "q"
    dev_sim_enabled: bool = False
    you: ClientInfo


class VoteTickMessage(BaseModel):
    type: Literal["vote_tick"] = "vote_tick"
    ply: int
    server_now_ms: int
    turn_ends_at_ms: int
    total_votes: int
    online_counts: OnlineCounts
    is_dead_heat: bool
    candidates: list[CandidateMove] = Field(default_factory=list)
    ticker: list[TickerEntry] = Field(default_factory=list)
    promotion_poll: PromotionPoll | None = None
    default_promotion: PromoPiece = "q"
    dev_sim_enabled: bool = False


class MoveExecutedMessage(BaseModel):
    type: Literal["move_executed"] = "move_executed"
    game_id: str
    ply: int
    fen: str
    move_uci: str
    move_san: str
    by_team: Team
    was_bot_fallback: bool
    vote_count: int
    total_votes: int
    top_countries: list[str] = Field(default_factory=list)
    eval_score: float
    eval_delta: float
    is_blunder: bool
    in_check: bool
    next_turn: Team
    default_promotion: PromoPiece = "q"
    server_now_ms: int
    turn_ends_at_ms: int


class GameOverMessage(BaseModel):
    type: Literal["game_over"] = "game_over"
    server_now_ms: int
    turn_ends_at_ms: int
    receipt: MatchReceipt
    series: SeriesStats
    leaderboard: list[LeaderboardEntry] = Field(default_factory=list)


class MatchStartedMessage(BaseModel):
    type: Literal["match_started"] = "match_started"
    game_id: str
    ply: int
    fen: str
    turn: Team
    champion: ChampionInfo
    series: SeriesStats
    leaderboard: list[LeaderboardEntry] = Field(default_factory=list)
    server_now_ms: int
    turn_ends_at_ms: int
    eval_score: float


class PongMessage(BaseModel):
    type: Literal["pong"] = "pong"
    client_ts_ms: int
    server_now_ms: int


class CastVoteMessage(BaseModel):
    type: Literal["cast_vote"] = "cast_vote"
    ply: int
    uci: str


class CastPromoVoteMessage(BaseModel):
    type: Literal["cast_promo_vote"] = "cast_promo_vote"
    piece: PromoPiece


class PingMessage(BaseModel):
    type: Literal["ping"] = "ping"
    client_ts_ms: int


class DevSimToggleMessage(BaseModel):
    type: Literal["dev_sim_toggle"] = "dev_sim_toggle"
    enabled: bool
