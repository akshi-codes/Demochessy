import { useCallback, useEffect, useRef, useState } from 'react';
import type { PromoPiece, ServerMessage, WorldBoardState } from '../types';
import { soundEngine } from '../utils/sounds';

const CLIENT_ID_KEY = 'worldboard_client_id';
const COUNTRY_OVERRIDE_KEY = 'worldboard_dev_country';
const SESSION_TOKEN_KEY = 'demochessy_session_token';
const START_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';

interface TurnstileApi {
  render: (
    container: HTMLElement,
    options: {
      sitekey: string;
      size?: string;
      callback?: (token: string) => void;
      'error-callback'?: () => void;
      'expired-callback'?: () => void;
    },
  ) => string;
  remove?: (widgetId: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

let turnstileScriptPromise: Promise<void> | null = null;

function loadTurnstileScript(): Promise<void> {
  if (typeof window === 'undefined') return Promise.reject(new Error('No window'));
  if (window.turnstile) return Promise.resolve();
  if (turnstileScriptPromise) return turnstileScriptPromise;
  turnstileScriptPromise = new Promise<void>((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => {
      turnstileScriptPromise = null;
      reject(new Error('Failed to load Turnstile script'));
    };
    document.head.appendChild(script);
  });
  return turnstileScriptPromise;
}

async function getTurnstileChallengeToken(siteKey: string): Promise<string> {
  await loadTurnstileScript();
  const api = window.turnstile;
  if (!api) throw new Error('Turnstile unavailable');
  return new Promise<string>((resolve, reject) => {
    const container = document.createElement('div');
    container.style.position = 'fixed';
    container.style.bottom = '-100px';
    container.style.left = '-100px';
    document.body.appendChild(container);
    let settled = false;
    let widgetId: string | null = null;
    const cleanup = () => {
      if (widgetId && api.remove) {
        try {
          api.remove(widgetId);
        } catch {
          // Ignore cleanup errors.
        }
      }
      container.remove();
    };
    const timer = window.setTimeout(() => {
      if (!settled) {
        settled = true;
        cleanup();
        reject(new Error('Turnstile timed out'));
      }
    }, 10_000);
    widgetId = api.render(container, {
      sitekey: siteKey,
      size: 'invisible',
      callback: (token) => {
        if (settled) return;
        settled = true;
        window.clearTimeout(timer);
        cleanup();
        resolve(token);
      },
      'error-callback': () => {
        if (settled) return;
        settled = true;
        window.clearTimeout(timer);
        cleanup();
        reject(new Error('Turnstile error'));
      },
    });
  });
}

function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_WS_URL?.trim();
  if (!configured) return '';
  try {
    const parsed = new URL(configured, window.location.href);
    const httpProto = parsed.protocol === 'wss:' ? 'https:' : 'http:';
    return `${httpProto}//${parsed.host}`;
  } catch {
    return '';
  }
}

async function ensureSessionToken(clientId: string): Promise<string | null> {
  const siteKey = import.meta.env.VITE_TURNSTILE_SITE_KEY?.trim();
  if (!siteKey) return null;

  try {
    const raw = sessionStorage.getItem(SESSION_TOKEN_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as { token: string; expMs: number };
      if (parsed.token && parsed.expMs > Date.now() + 60_000) {
        return parsed.token;
      }
    }
  } catch {
    // Ignore storage read errors.
  }

  const cfToken = await getTurnstileChallengeToken(siteKey);
  const res = await fetch(`${getApiBaseUrl()}/api/session`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ turnstile_token: cfToken, client_id: clientId }),
  });
  if (res.status === 429) {
    const err = new Error('RATE_LIMITED');
    err.name = 'SessionRateLimitError';
    throw err;
  }
  if (!res.ok) throw new Error(`Session failed: ${res.status}`);
  const data = (await res.json()) as { token: string; expires_in: number };
  try {
    sessionStorage.setItem(
      SESSION_TOKEN_KEY,
      JSON.stringify({ token: data.token, expMs: Date.now() + data.expires_in * 1000 }),
    );
  } catch {
    // Ignore storage write errors.
  }
  return data.token;
}

function getOrCreateClientId(): string {
  try {
    const existing = localStorage.getItem(CLIENT_ID_KEY);
    if (existing && /^[A-Za-z0-9_-]{8,64}$/.test(existing)) {
      return existing;
    }
  } catch {
    // Fallback below.
  }
  const generated =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `wb-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  try {
    localStorage.setItem(CLIENT_ID_KEY, generated);
  } catch {
    // Ignore storage failures.
  }
  return generated;
}

export function readInitialCountryOverride(): string | null {
  try {
    const params = new URLSearchParams(window.location.search);
    const fromUrl = params.get('country');
    if (fromUrl && /^[A-Za-z]{2}$/.test(fromUrl.trim())) {
      return fromUrl.trim().toUpperCase();
    }
    const stored = localStorage.getItem(COUNTRY_OVERRIDE_KEY);
    if (stored && /^[A-Za-z]{2}$/.test(stored.trim())) {
      return stored.trim().toUpperCase();
    }
  } catch {
    // Ignore.
  }
  return null;
}

function buildWsUrl(
  clientId: string,
  countryOverride: string | null,
): string {
  const configured = import.meta.env.VITE_WS_URL?.trim();
  let base: string;
  if (configured) {
    base = configured;
  } else {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    base = `${protocol}//${window.location.host}/ws`;
  }
  const url = new URL(base, window.location.href);
  url.searchParams.set('client_id', clientId);
  if (countryOverride) {
    url.searchParams.set('country', countryOverride);
  }
  return url.toString();
}

const INITIAL_STATE: WorldBoardState = {
  connected: false,
  reconnecting: false,
  connectionNotice: null,
  gameId: 'WB-001',
  phase: 'VOTING',
  ply: 0,
  fen: START_FEN,
  turn: 'CHAMPION',
  champion: { code: 'IN', name: 'India', reign_wins: 0, best_reign: 0 },
  series: { total_matches: 0, champion_defenses: 0, world_wins: 0, draws: 0 },
  leaderboard: [],
  turnEndsAtMs: Date.now() + 10_000,
  turnDurationMs: 10_000,
  clockOffsetMs: 0,
  evalScore: 0.2,
  onlineCounts: { CHAMPION: 0, WORLD: 0 },
  totalVotes: 0,
  isDeadHeat: false,
  candidates: [],
  ticker: [],
  lastMove: null,
  moveHistory: [],
  receipt: null,
  promotionPoll: null,
  defaultPromotion: 'q',
  myPromoVote: null,
  devSimEnabled: false,
  you: null,
  myVote: null,
  syncAgreed: 0,
  syncVotesCast: 0,
  syncRate: 0,
  flashArrow: null,
  inCheck: false,
};

export interface UseWorldBoardWSResult {
  state: WorldBoardState;
  countryOverride: string | null;
  castVote: (uci: string) => void;
  castPromoVote: (piece: PromoPiece) => void;
  toggleDevSim: (enabled: boolean) => void;
  switchCountryOverride: (countryCode: string | null) => void;
}

export function useWorldBoardWS(): UseWorldBoardWSResult {
  const [state, setState] = useState<WorldBoardState>(INITIAL_STATE);
  const [countryOverride, setCountryOverride] = useState<string | null>(() =>
    import.meta.env.VITE_ALLOW_DEV_TOOLS === 'true' ? readInitialCountryOverride() : null,
  );

  const clientIdRef = useRef<string>(getOrCreateClientId());
  const wsRef = useRef<WebSocket | null>(null);
  const votesByPlyRef = useRef<Map<number, string>>(new Map());
  const reconnectTimerRef = useRef<number | null>(null);
  const flashTimerRef = useRef<number | null>(null);
  const reconnectAttemptRef = useRef<number>(0);
  const intentionalCloseRef = useRef<boolean>(false);
  const roomFullRef = useRef<boolean>(false);
  const latestPlyRef = useRef<number>(0);

  const clearTimers = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
  }, []);

  const handleMessage = useCallback((msg: ServerMessage) => {
    const clientNow = Date.now();
    switch (msg.type) {
      case 'state_sync': {
        reconnectAttemptRef.current = 0;
        roomFullRef.current = false;
        const offset = msg.server_now_ms - clientNow;
        latestPlyRef.current = msg.ply;
        if (msg.you.current_vote) {
          votesByPlyRef.current.set(msg.ply, msg.you.current_vote);
        }
        try {
          localStorage.setItem(CLIENT_ID_KEY, msg.you.client_id);
        } catch {
          // Ignore.
        }
        clientIdRef.current = msg.you.client_id;
        setState((prev) => ({
          ...prev,
          connected: true,
          reconnecting: false,
          connectionNotice: null,
          gameId: msg.game_id,
          phase: msg.phase,
          ply: msg.ply,
          fen: msg.fen,
          turn: msg.turn,
          champion: msg.champion,
          series: msg.series,
          leaderboard: msg.leaderboard ?? prev.leaderboard,
          turnEndsAtMs: msg.turn_ends_at_ms,
          turnDurationMs:
            msg.phase === 'VOTING'
              ? Math.max(2000, msg.turn_ends_at_ms - msg.server_now_ms > prev.turnDurationMs ? msg.turn_ends_at_ms - msg.server_now_ms : prev.turnDurationMs)
              : 15_000,
          clockOffsetMs: offset,
          evalScore: msg.eval_score,
          onlineCounts: msg.online_counts,
          totalVotes: msg.total_votes,
          candidates: msg.candidates,
          ticker: msg.ticker,
          lastMove: msg.last_move,
          moveHistory: msg.move_history,
          receipt: msg.pending_receipt,
          promotionPoll: msg.promotion_poll,
          defaultPromotion: msg.default_promotion,
          myPromoVote: msg.you.current_promo_vote,
          devSimEnabled: msg.dev_sim_enabled,
          you: msg.you,
          myVote: msg.you.current_vote,
          isDeadHeat: false,
        }));
        break;
      }

      case 'vote_tick': {
        const offset = msg.server_now_ms - clientNow;
        setState((prev) => {
          if (msg.ply !== prev.ply && prev.phase === 'VOTING') {
            return prev;
          }
          return {
            ...prev,
            clockOffsetMs: offset,
            turnEndsAtMs: msg.turn_ends_at_ms,
            totalVotes: msg.total_votes,
            onlineCounts: msg.online_counts,
            isDeadHeat: msg.is_dead_heat,
            candidates: msg.candidates,
            ticker: msg.ticker,
            promotionPoll: msg.promotion_poll,
            defaultPromotion: msg.default_promotion,
            devSimEnabled: msg.dev_sim_enabled,
          };
        });
        break;
      }

      case 'move_executed': {
        const offset = msg.server_now_ms - clientNow;
        const votedPly = msg.ply - 1;
        const myPriorVote = votesByPlyRef.current.get(votedPly) ?? null;
        latestPlyRef.current = msg.ply;

        if (msg.in_check) {
          soundEngine.playCheck();
        } else if (msg.move_san.includes('x')) {
          soundEngine.playCapture();
        } else {
          soundEngine.playMove();
        }

        if (flashTimerRef.current !== null) {
          window.clearTimeout(flashTimerRef.current);
        }
        flashTimerRef.current = window.setTimeout(() => {
          setState((prev) => ({ ...prev, flashArrow: null }));
        }, 1050);

        setState((prev) => {
          const nextVotesCast = myPriorVote !== null ? prev.syncVotesCast + 1 : prev.syncVotesCast;
          const nextAgreed =
            myPriorVote !== null && myPriorVote === msg.move_uci
              ? prev.syncAgreed + 1
              : prev.syncAgreed;
          const nextSyncRate = nextVotesCast > 0 ? Math.round((nextAgreed / nextVotesCast) * 100) : 0;

          const record = {
            ply: msg.ply,
            san: msg.move_san,
            uci: msg.move_uci,
            team: msg.by_team,
            eval_score: msg.eval_score,
            eval_delta: msg.eval_delta,
            is_blunder: msg.is_blunder,
            was_bot_fallback: msg.was_bot_fallback,
            vote_count: msg.vote_count,
            top_countries: msg.top_countries,
          };

          const duration = Math.max(1000, msg.turn_ends_at_ms - msg.server_now_ms);
          return {
            ...prev,
            gameId: msg.game_id,
            ply: msg.ply,
            fen: msg.fen,
            turn: msg.next_turn,
            clockOffsetMs: offset,
            turnEndsAtMs: msg.turn_ends_at_ms,
            turnDurationMs: duration,
            evalScore: msg.eval_score,
            totalVotes: 0,
            isDeadHeat: false,
            candidates: [],
            myVote: null,
            promotionPoll: null,
            defaultPromotion: msg.default_promotion,
            myPromoVote: null,
            lastMove: record,
            moveHistory: prev.moveHistory.some((m) => m.ply === record.ply)
              ? prev.moveHistory
              : [...prev.moveHistory, record],
            syncAgreed: nextAgreed,
            syncVotesCast: nextVotesCast,
            syncRate: nextSyncRate,
            inCheck: msg.in_check,
            flashArrow: {
              uci: msg.move_uci,
              team: msg.by_team,
              ts: clientNow,
            },
          };
        });
        break;
      }

      case 'game_over': {
        const offset = msg.server_now_ms - clientNow;
        if (msg.receipt.next_champion.crowned) {
          soundEngine.playCrownTransfer();
        } else {
          soundEngine.playGameOver();
        }
        setState((prev) => ({
          ...prev,
          phase: 'COOLDOWN',
          clockOffsetMs: offset,
          turnEndsAtMs: msg.turn_ends_at_ms,
          turnDurationMs: Math.max(1000, msg.turn_ends_at_ms - msg.server_now_ms),
          receipt: msg.receipt,
          promotionPoll: null,
          myPromoVote: null,
          series: msg.series,
          leaderboard: msg.leaderboard ?? prev.leaderboard,
          isDeadHeat: false,
          candidates: [],
          myVote: null,
        }));
        break;
      }

      case 'match_started': {
        const offset = msg.server_now_ms - clientNow;
        votesByPlyRef.current.clear();
        latestPlyRef.current = 0;
        setState((prev) => {
          const reassignedYou = prev.you
            ? {
                ...prev.you,
                team:
                  prev.you.country !== 'UN' && prev.you.country === msg.champion.code
                    ? ('CHAMPION' as const)
                    : ('WORLD' as const),
                current_vote: null,
              }
            : null;
          return {
            ...prev,
            gameId: msg.game_id,
            phase: 'VOTING',
            ply: 0,
            fen: msg.fen,
            turn: msg.turn,
            champion: msg.champion,
            series: msg.series,
            leaderboard: msg.leaderboard ?? prev.leaderboard,
            clockOffsetMs: offset,
            turnEndsAtMs: msg.turn_ends_at_ms,
            turnDurationMs: Math.max(1000, msg.turn_ends_at_ms - msg.server_now_ms),
            evalScore: msg.eval_score,
            totalVotes: 0,
            isDeadHeat: false,
            candidates: [],
            ticker: [],
            lastMove: null,
            moveHistory: [],
            receipt: null,
            promotionPoll: null,
            defaultPromotion: 'q',
            myPromoVote: null,
            myVote: null,
            syncAgreed: 0,
            syncVotesCast: 0,
            syncRate: 0,
            flashArrow: null,
            inCheck: false,
            you: reassignedYou,
          };
        });
        break;
      }

      case 'pong': {
        const rtt = Math.max(0, clientNow - msg.client_ts_ms);
        const estimatedServerNow = msg.server_now_ms + rtt / 2;
        setState((prev) => ({
          ...prev,
          clockOffsetMs: estimatedServerNow - clientNow,
        }));
        break;
      }

      case 'room_full': {
        roomFullRef.current = true;
        setState((prev) => ({
          ...prev,
          connected: false,
          reconnecting: true,
          connectionNotice: msg.message || 'The room is full, please try again shortly',
        }));
        break;
      }
    }
  }, []);

  useEffect(() => {
    intentionalCloseRef.current = false;

    const connect = () => {
      clearTimers();
      void (async () => {
        let sessionToken: string | null = null;
        try {
          sessionToken = await ensureSessionToken(clientIdRef.current);
        } catch (err) {
          if (intentionalCloseRef.current) return;
          const isRateLimited = err instanceof Error && err.name === 'SessionRateLimitError';
          setState((prev) => ({
            ...prev,
            connected: false,
            reconnecting: true,
            connectionNotice: isRateLimited ? 'Busy, retrying…' : prev.connectionNotice,
          }));
          const jitter = Math.floor(Math.random() * 800);
          const delay = isRateLimited
            ? Math.min(15_000, 1500 * 2 ** reconnectAttemptRef.current) + jitter
            : Math.min(8000, 500 * 2 ** reconnectAttemptRef.current) + jitter;
          reconnectAttemptRef.current += 1;
          reconnectTimerRef.current = window.setTimeout(connect, delay);
          return;
        }
        if (intentionalCloseRef.current) return;
        const url = buildWsUrl(clientIdRef.current, countryOverride);
        const ws = new WebSocket(url);
        wsRef.current = ws;

        ws.onopen = () => {
          if (sessionToken) {
            // Send HMAC session token as the first frame so it never appears in URLs/logs.
            ws.send(JSON.stringify({ type: 'auth', token: sessionToken }));
          }
        };

        ws.onmessage = (event) => {
          try {
            const parsed = JSON.parse(event.data as string) as ServerMessage;
            if (parsed && typeof parsed.type === 'string') {
              handleMessage(parsed);
            }
          } catch {
            // Ignore malformed frame.
          }
        };

        ws.onclose = (event) => {
          // Ignore close events from superseded sockets so they never wipe current notices.
          if (wsRef.current !== ws) {
            return;
          }
          wsRef.current = null;

          // Clear expired/rejected session token so next reconnect refreshes it.
          if (event.code === 1008) {
            try {
              sessionStorage.removeItem(SESSION_TOKEN_KEY);
            } catch {
              // Ignore.
            }
          }
          const isRoomFull = event.code === 1013 || roomFullRef.current;
          roomFullRef.current = false;
          if (intentionalCloseRef.current) return;

          setState((prev) => ({
            ...prev,
            connected: false,
            reconnecting: true,
            connectionNotice: isRoomFull
              ? 'The room is full, please try again shortly'
              : null,
          }));
          // Retry slowly with jitter when room is full (1013); otherwise standard backoff with jitter.
          const jitter = Math.floor(Math.random() * (isRoomFull ? 2000 : 500));
          const delay = isRoomFull
            ? Math.min(30_000, 4000 * 2 ** reconnectAttemptRef.current) + jitter
            : Math.min(8000, 400 * 2 ** reconnectAttemptRef.current) + jitter;
          reconnectAttemptRef.current += 1;
          reconnectTimerRef.current = window.setTimeout(connect, delay);
        };
      })();
    };

    connect();

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        const ws = wsRef.current;
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'ping', client_ts_ms: Date.now() }));
        } else if (!ws) {
          connect();
        }
      }
    };

    document.addEventListener('visibilitychange', handleVisibility);

    return () => {
      intentionalCloseRef.current = true;
      document.removeEventListener('visibilitychange', handleVisibility);
      clearTimers();
      if (flashTimerRef.current !== null) window.clearTimeout(flashTimerRef.current);
      const ws = wsRef.current;
      wsRef.current = null;
      if (ws) ws.close();
    };
  }, [clearTimers, countryOverride, handleMessage]);

  const castVote = useCallback((uci: string) => {
    const clean = uci.trim().toLowerCase();
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;

    const activePly = latestPlyRef.current;
    votesByPlyRef.current.set(activePly, clean);
    ws.send(JSON.stringify({ type: 'cast_vote', ply: activePly, uci: clean }));
    soundEngine.playVoteClick();
    setState((prev) => {
      if (prev.phase !== 'VOTING' || !prev.you?.can_vote || prev.you.team !== prev.turn) {
        return prev;
      }
      return { ...prev, myVote: clean };
    });
  }, []);

  const castPromoVote = useCallback((piece: PromoPiece) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ type: 'cast_promo_vote', piece }));
    soundEngine.playVoteClick();
    setState((prev) => {
      if (
        prev.phase !== 'VOTING' ||
        !prev.promotionPoll ||
        !prev.you?.can_vote ||
        prev.you.team !== prev.promotionPoll.team
      ) {
        return prev;
      }
      return { ...prev, myPromoVote: piece };
    });
  }, []);

  const toggleDevSim = useCallback((enabled: boolean) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    ws.send(JSON.stringify({ type: 'dev_sim_toggle', enabled }));
  }, []);

  const switchCountryOverride = useCallback((code: string | null) => {
    const normalized = code ? code.trim().toUpperCase() : null;
    try {
      if (normalized) {
        localStorage.setItem(COUNTRY_OVERRIDE_KEY, normalized);
      } else {
        localStorage.removeItem(COUNTRY_OVERRIDE_KEY);
      }
    } catch {
      // Ignore.
    }
    setCountryOverride(normalized);
  }, []);

  return {
    state,
    countryOverride,
    castVote,
    castPromoVote,
    toggleDevSim,
    switchCountryOverride,
  };
}
