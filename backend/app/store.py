from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from app.geo import UNKNOWN_COUNTRY, normalize_country_code
from app.models import MatchReceipt, SeriesStats

MAX_MATCH_HISTORY = 20


class PersistedState(BaseModel):
    match_counter: int = 1
    champion_code: str = "IN"
    reign_wins: int = 0
    best_reign: int = 0
    series: SeriesStats = Field(default_factory=SeriesStats)
    country_titles: dict[str, int] = Field(default_factory=dict)
    match_history: list[MatchReceipt] = Field(default_factory=list)


class StateStore:
    """Atomic JSON snapshot store for King of the Hill persistence."""

    def __init__(self, data_dir: Path, initial_champion_country: str = "IN") -> None:
        self.data_dir = Path(data_dir)
        self.file_path = self.data_dir / "state.json"
        safe_champion = normalize_country_code(initial_champion_country)
        self._default_champion = "IN" if safe_champion == UNKNOWN_COUNTRY else safe_champion

    def load(self) -> PersistedState:
        if not self.file_path.exists():
            return PersistedState(champion_code=self._default_champion)
        try:
            raw = self.file_path.read_text(encoding="utf-8")
            state = PersistedState.model_validate_json(raw)
        except (OSError, ValueError):
            return PersistedState(champion_code=self._default_champion)

        normalized = normalize_country_code(state.champion_code)
        if normalized == UNKNOWN_COUNTRY:
            state.champion_code = self._default_champion
        else:
            state.champion_code = normalized
        if state.match_counter < 1:
            state.match_counter = 1
        if len(state.match_history) > MAX_MATCH_HISTORY:
            state.match_history = state.match_history[-MAX_MATCH_HISTORY:]
        return state

    def save(self, state: PersistedState) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        trimmed = state.model_copy(
            update={"match_history": list(state.match_history[-MAX_MATCH_HISTORY:])}
        )
        payload = json.dumps(trimmed.model_dump(mode="json"), indent=2, ensure_ascii=True)
        fd, tmp_name = tempfile.mkstemp(
            prefix="state.",
            suffix=".tmp",
            dir=str(self.data_dir),
            text=True,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_name, self.file_path)
        except BaseException:
            if os.path.exists(tmp_name):
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
            raise
