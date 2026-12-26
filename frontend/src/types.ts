export type Team = 'CHAMPION' | 'WORLD';
export type Phase = 'VOTING' | 'COOLDOWN';
export type Winner = 'CHAMPION' | 'WORLD' | 'DRAW';
export type PromoPiece = 'q' | 'r' | 'b' | 'n';
export type Termination =
  | 'CHECKMATE'
  | 'STALEMATE'
  | 'INSUFFICIENT_MATERIAL'
  | 'THREEFOLD_REPETITION'
  | 'FIFTY_MOVE_RULE'
  | 'MAX_PLIES';

export interface ChampionInfo {
  code: string;
  name: string;
  reign_wins: number;
  best_reign: number;
}

export interface PreviousChampionInfo {
  code: string;
  name: string;
  reign_wins: number;
}

export interface NextChampionInfo {
  code: string;
  name: string;
  reign_wins: number;
  best_reign: number;
  crowned: boolean;
}

export interface SeriesStats {
  total_matches: number;
  champion_defenses: number;
  world_wins: number;
  draws: number;
}

export interface LeaderboardEntry {
  code: string;
  name: string;
  wins: number;
}

export interface CandidateMove {
  uci: string;
  san: string;
  count: number;
  pct: number;
  top_countries: string[];
}

export interface TickerEntry {
  country: string;
  san: string;
  ts_ms: number;
}

export interface BlunderInfo {
  move_number: number;
  san: string;
  team: Team;
  eval_drop: number;
  votes: number;
  top_countries: string[];
}

export interface MoveRecord {
  ply: number;
  san: string;
  uci: string;
  team: Team;
  eval_score: number;
  eval_delta: number;
  is_blunder: boolean;
  was_bot_fallback: boolean;
  vote_count: number;
  top_countries: string[];
}

export interface MvpCountry {
  code: string;
  name: string;
  share_pct: number;
}

export interface MatchReceipt {
  game_id: string;
  winner: Winner;
  termination: Termination;
  total_moves: number;
  final_fen: string;
  previous_champion: PreviousChampionInfo;
  next_champion: NextChampionInfo;
  mvp_country: MvpCountry | null;
  biggest_blunder: BlunderInfo | null;
}

export interface PromotionPoll {
  team: Team;
  options: Record<PromoPiece, number>;
  leading: PromoPiece;
  total_votes: number;
}

export interface ClientInfo {
  client_id: string;
  country: string;
  country_name: string;
  team: Team;
  can_vote: boolean;
  current_vote: string | null;
  current_promo_vote: PromoPiece | null;
}

export interface OnlineCounts {
  CHAMPION: number;
  WORLD: number;
}

export interface StateSyncMessage {
  type: 'state_sync';
  game_id: string;
  phase: Phase;
  ply: number;
  fen: string;
  turn: Team;
  champion: ChampionInfo;
  series: SeriesStats;
  leaderboard?: LeaderboardEntry[];
  server_now_ms: number;
  turn_ends_at_ms: number;
  eval_score: number;
  online_counts: OnlineCounts;
  total_votes: number;
  candidates: CandidateMove[];
  ticker: TickerEntry[];
  last_move: MoveRecord | null;
  move_history: MoveRecord[];
  pending_receipt: MatchReceipt | null;
  promotion_poll: PromotionPoll | null;
  default_promotion: PromoPiece;
  dev_sim_enabled: boolean;
  you: ClientInfo;
}

export interface VoteTickMessage {
  type: 'vote_tick';
  ply: number;
  server_now_ms: number;
  turn_ends_at_ms: number;
  total_votes: number;
  online_counts: OnlineCounts;
  is_dead_heat: boolean;
  candidates: CandidateMove[];
  ticker: TickerEntry[];
  promotion_poll: PromotionPoll | null;
  default_promotion: PromoPiece;
  dev_sim_enabled: boolean;
}

export interface MoveExecutedMessage {
  type: 'move_executed';
  game_id: string;
  ply: number;
  fen: string;
  move_uci: string;
  move_san: string;
  by_team: Team;
  was_bot_fallback: boolean;
  vote_count: number;
  total_votes: number;
  top_countries: string[];
  eval_score: number;
  eval_delta: number;
  is_blunder: boolean;
  in_check: boolean;
  next_turn: Team;
  default_promotion: PromoPiece;
  server_now_ms: number;
  turn_ends_at_ms: number;
}

export interface GameOverMessage {
  type: 'game_over';
  server_now_ms: number;
  turn_ends_at_ms: number;
  receipt: MatchReceipt;
  series: SeriesStats;
  leaderboard?: LeaderboardEntry[];
}

export interface MatchStartedMessage {
  type: 'match_started';
  game_id: string;
  ply: number;
  fen: string;
  turn: Team;
  champion: ChampionInfo;
  series: SeriesStats;
  leaderboard?: LeaderboardEntry[];
  server_now_ms: number;
  turn_ends_at_ms: number;
  eval_score: number;
}

export interface PongMessage {
  type: 'pong';
  client_ts_ms: number;
  server_now_ms: number;
}

export interface RoomFullMessage {
  type: 'room_full';
  message: string;
}

export type ServerMessage =
  | StateSyncMessage
  | VoteTickMessage
  | MoveExecutedMessage
  | GameOverMessage
  | MatchStartedMessage
  | PongMessage
  | RoomFullMessage;

export interface FlashArrow {
  uci: string;
  team: Team;
  ts: number;
}

export interface WorldBoardState {
  connected: boolean;
  reconnecting: boolean;
  connectionNotice: string | null;
  gameId: string;
  phase: Phase;
  ply: number;
  fen: string;
  turn: Team;
  champion: ChampionInfo;
  series: SeriesStats;
  leaderboard: LeaderboardEntry[];
  turnEndsAtMs: number;
  turnDurationMs: number;
  clockOffsetMs: number;
  evalScore: number;
  onlineCounts: OnlineCounts;
  totalVotes: number;
  isDeadHeat: boolean;
  candidates: CandidateMove[];
  ticker: TickerEntry[];
  lastMove: MoveRecord | null;
  moveHistory: MoveRecord[];
  receipt: MatchReceipt | null;
  promotionPoll: PromotionPoll | null;
  defaultPromotion: PromoPiece;
  myPromoVote: PromoPiece | null;
  devSimEnabled: boolean;
  you: ClientInfo | null;
  myVote: string | null;
  syncAgreed: number;
  syncVotesCast: number;
  syncRate: number;
  flashArrow: FlashArrow | null;
  inCheck: boolean;
}
