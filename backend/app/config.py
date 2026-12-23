from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from app.geo import UNKNOWN_COUNTRY, normalize_country_code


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
    turn_seconds: float = 10.0
    cooldown_seconds: float = 15.0
    max_plies: int = 240
    initial_champion_country: str = "IN"
    tick_interval_ms: int = 250
    allow_country_override: bool = True
    allow_dev_tools: bool = True
    allowed_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    max_clients_per_ip: int = 8
    vote_rate_limit_per_sec: int = 5
    data_dir: Path = Path("./data")

    @property
    def turn_duration_ms(self) -> int:
        return int(round(self.turn_seconds * 1000))

    @property
    def cooldown_duration_ms(self) -> int:
        return int(round(self.cooldown_seconds * 1000))


def load_settings() -> Settings:
    raw_champion = os.getenv("INITIAL_CHAMPION_COUNTRY", "IN")
    champion = normalize_country_code(raw_champion)
    if champion == UNKNOWN_COUNTRY:
        champion = "IN"

    return Settings(
        turn_seconds=_parse_float(os.getenv("TURN_SECONDS"), 10.0, minimum=0.5),
        cooldown_seconds=_parse_float(os.getenv("COOLDOWN_SECONDS"), 15.0, minimum=0.5),
        max_plies=_parse_int(os.getenv("MAX_PLIES"), 240, minimum=2),
        initial_champion_country=champion,
        tick_interval_ms=_parse_int(os.getenv("TICK_INTERVAL_MS"), 250, minimum=50),
        allow_country_override=_parse_bool(os.getenv("ALLOW_COUNTRY_OVERRIDE"), True),
        allow_dev_tools=_parse_bool(os.getenv("ALLOW_DEV_TOOLS"), True),
        allowed_origins=_parse_origins(
            os.getenv("ALLOWED_ORIGINS"),
            ("http://localhost:5173", "http://127.0.0.1:5173"),
        ),
        max_clients_per_ip=_parse_int(os.getenv("MAX_CLIENTS_PER_IP"), 8, minimum=1),
        vote_rate_limit_per_sec=_parse_int(os.getenv("VOTE_RATE_LIMIT_PER_SEC"), 5, minimum=1),
        data_dir=Path(os.getenv("DATA_DIR", "./data")),
    )
