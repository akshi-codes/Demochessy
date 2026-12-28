from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from app.geo import UNKNOWN_COUNTRY, normalize_country_code

_KNOWN_TURNSTILE_TEST_PREFIXES = ("1x0000", "2x0000", "3x0000")


def _parse_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_int(value: str | None, default: int, minimum: int = 1) -> int:
    if value is None:
        return default
    try:
        parsed = int(value.strip())
    except ValueError:
        return default
    return max(minimum, parsed)


def _parse_float(value: str | None, default: float, minimum: float = 0.1) -> float:
    if value is None:
        return default
    try:
        parsed = float(value.strip())
    except ValueError:
        return default
    return max(minimum, parsed)


def _parse_origins(value: str | None, default: tuple[str, ...]) -> tuple[str, ...]:
    if not value or not value.strip():
        return default
    origins = tuple(item.strip() for item in value.split(",") if item.strip())
    return origins or default


@dataclass(frozen=True)
class Settings:
    app_env: str = "production"
    turn_seconds: float = 10.0
    cooldown_seconds: float = 15.0
    max_plies: int = 240
    initial_champion_country: str = "IN"
    tick_interval_ms: int = 250
    allow_country_override: bool = False
    allow_dev_tools: bool = False
    trust_cf_headers_only: bool = True
    allowed_origins: tuple[str, ...] = ("https://demochessy.akshayshet.in",)
    max_clients_per_ip: int = 50
    max_sockets_per_client: int = 5
    max_sockets_per_ip: int = 200
    max_total_connections: int = 1500
    ws_send_timeout_s: float = 1.0
    ws_auth_timeout_s: float = 5.0
    ws_max_size: int = 4096
    ws_frame_rate_limit_per_sec: int = 20
    bot_timeout_s: float = 1.2
    bot_elo: int = 1600
    stockfish_path: str = ""
    vote_rate_limit_per_sec: int = 5
    session_rate_limit_per_min: int = 120
    turnstile_secret_key: str = ""
    turnstile_expected_hostname: str = ""
    turnstile_expected_action: str = ""
    session_secret: str = field(default_factory=lambda: secrets.token_hex(32))
    session_secret_configured: bool = False
    session_ttl_seconds: int = 86_400
    data_dir: Path = Path("./data")

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def turn_duration_ms(self) -> int:
        return int(round(self.turn_seconds * 1000))

    @property
    def cooldown_duration_ms(self) -> int:
        return int(round(self.cooldown_seconds * 1000))

    @property
    def turnstile_enabled(self) -> bool:
        return bool(self.turnstile_secret_key.strip())


def is_turnstile_test_key(secret_key: str) -> bool:
    cleaned = secret_key.strip()
    return any(cleaned.startswith(prefix) for prefix in _KNOWN_TURNSTILE_TEST_PREFIXES)


def validate_startup_settings(settings: Settings) -> None:
    """Fail fast in production if required secrets or safe origins are missing."""
    if not settings.is_production:
        return

    errors: list[str] = []
    if not settings.session_secret_configured or len(settings.session_secret.strip()) < 32:
        errors.append("SESSION_SECRET must be explicitly set (>= 32 chars) in production.")
    if not settings.turnstile_secret_key.strip():
        errors.append("TURNSTILE_SECRET_KEY must be set in production.")
    elif is_turnstile_test_key(settings.turnstile_secret_key):
        errors.append("TURNSTILE_SECRET_KEY cannot be a Cloudflare test key in production.")
    if not settings.allowed_origins or "*" in settings.allowed_origins:
        errors.append("ALLOWED_ORIGINS cannot be empty or wildcard '*' in production.")
    if settings.allow_dev_tools:
        errors.append("ALLOW_DEV_TOOLS must be false in production.")
    if settings.allow_country_override:
        errors.append("ALLOW_COUNTRY_OVERRIDE must be false in production.")
    if errors:
        raise RuntimeError("Invalid production configuration: " + " ".join(errors))


def load_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "production").strip().lower() or "production"
    is_prod = app_env == "production"
    raw_champion = os.getenv("INITIAL_CHAMPION_COUNTRY", "IN")
    champion = normalize_country_code(raw_champion)
    if champion == UNKNOWN_COUNTRY:
        champion = "IN"

    env_session_secret = os.getenv("SESSION_SECRET", "").strip()
    default_origins = (
        ("https://demochessy.akshayshet.in",)
        if is_prod
        else ("http://localhost:5173", "http://127.0.0.1:5173")
    )
    return Settings(
        app_env=app_env,
        turn_seconds=_parse_float(os.getenv("TURN_SECONDS"), 10.0, minimum=0.5),
        cooldown_seconds=_parse_float(os.getenv("COOLDOWN_SECONDS"), 15.0, minimum=0.5),
        max_plies=_parse_int(os.getenv("MAX_PLIES"), 240, minimum=2),
        initial_champion_country=champion,
        tick_interval_ms=_parse_int(os.getenv("TICK_INTERVAL_MS"), 250, minimum=50),
        # Safe by default: both dev flags are FALSE unless explicitly opted in.
        allow_country_override=_parse_bool(os.getenv("ALLOW_COUNTRY_OVERRIDE"), False),
        allow_dev_tools=_parse_bool(os.getenv("ALLOW_DEV_TOOLS"), False),
        trust_cf_headers_only=_parse_bool(os.getenv("TRUST_CF_HEADERS_ONLY"), is_prod),
        allowed_origins=_parse_origins(os.getenv("ALLOWED_ORIGINS"), default_origins),
        max_clients_per_ip=_parse_int(os.getenv("MAX_CLIENTS_PER_IP"), 50, minimum=1),
        max_sockets_per_client=_parse_int(os.getenv("MAX_SOCKETS_PER_CLIENT"), 5, minimum=1),
        max_sockets_per_ip=_parse_int(os.getenv("MAX_SOCKETS_PER_IP"), 200, minimum=1),
        max_total_connections=_parse_int(os.getenv("MAX_TOTAL_CONNECTIONS"), 1500, minimum=1),
        ws_send_timeout_s=_parse_float(os.getenv("WS_SEND_TIMEOUT_S"), 1.0, minimum=0.1),
        ws_auth_timeout_s=_parse_float(os.getenv("WS_AUTH_TIMEOUT_S"), 5.0, minimum=0.5),
        ws_max_size=_parse_int(os.getenv("WS_MAX_SIZE"), 4096, minimum=256),
        ws_frame_rate_limit_per_sec=_parse_int(os.getenv("WS_FRAME_RATE_LIMIT_PER_SEC"), 20, minimum=1),
        bot_timeout_s=_parse_float(os.getenv("BOT_TIMEOUT_S"), 1.2, minimum=0.2),
        bot_elo=min(3190, _parse_int(os.getenv("BOT_ELO"), 1600, minimum=1320)),
        stockfish_path=os.getenv("STOCKFISH_PATH", "").strip(),
        vote_rate_limit_per_sec=_parse_int(os.getenv("VOTE_RATE_LIMIT_PER_SEC"), 5, minimum=1),
        session_rate_limit_per_min=_parse_int(os.getenv("SESSION_RATE_LIMIT_PER_MIN"), 120, minimum=1),
        turnstile_secret_key=os.getenv("TURNSTILE_SECRET_KEY", "").strip(),
        turnstile_expected_hostname=os.getenv("TURNSTILE_EXPECTED_HOSTNAME", "").strip(),
        turnstile_expected_action=os.getenv("TURNSTILE_EXPECTED_ACTION", "").strip(),
        session_secret=env_session_secret if env_session_secret else secrets.token_hex(32),
        session_secret_configured=bool(env_session_secret),
        session_ttl_seconds=_parse_int(os.getenv("SESSION_TTL_SECONDS"), 86_400, minimum=60),
        data_dir=Path(os.getenv("DATA_DIR", "./data")),
    )
