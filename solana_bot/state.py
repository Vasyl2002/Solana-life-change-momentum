from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any


class AlertState:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._data: dict[str, Any] = {"alerts": {}, "started_at": int(time.time())}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._data = {"alerts": {}, "started_at": int(time.time())}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def should_alert(self, key: str, edge_pct: float, cooldown_sec: int, improve_pp: float) -> bool:
        now = int(time.time())
        prev = (self._data.get("alerts") or {}).get(key) or {}
        last_ts = int(prev.get("ts") or 0)
        last_edge = float(prev.get("edge_pct") or 0)
        if last_ts and now - last_ts < cooldown_sec:
            return edge_pct >= last_edge + improve_pp
        return True

    def mark(self, key: str, edge_pct: float) -> None:
        alerts = self._data.setdefault("alerts", {})
        alerts[key] = {"ts": int(time.time()), "edge_pct": edge_pct}
        self.save()

    def observe_candidate(
        self,
        key: str,
        edge_pct: float,
        *,
        min_edge_pct: float,
        required: int,
        max_age_sec: int,
    ) -> bool:
        """Record a silent observation and say when it has persisted enough."""
        candidates = self._data.setdefault("candidates", {})
        now = int(time.time())
        if edge_pct < min_edge_pct:
            candidates.pop(key, None)
            self.save()
            return False
        previous = candidates.get(key) or {}
        previous_ts = int(previous.get("ts") or 0)
        count = int(previous.get("count") or 0) + 1
        if not previous_ts or now - previous_ts > max_age_sec:
            count = 1
        candidates[key] = {"ts": now, "count": count, "edge_pct": edge_pct}
        self.save()
        return count >= required

    def clear_candidate(self, key: str) -> None:
        candidates = self._data.get("candidates") or {}
        if key in candidates:
            candidates.pop(key, None)
            self.save()

    def last_heartbeat_day(self) -> str | None:
        day = self._data.get("heartbeat_day")
        return str(day) if day else None

    def mark_heartbeat_day(self, day: str) -> None:
        self._data["heartbeat_day"] = day
        self._data["heartbeat_ts"] = int(time.time())
        self.save()

    def did_startup(self) -> bool:
        return bool(self._data.get("startup_sent"))

    def mark_startup(self) -> None:
        self._data["startup_sent"] = True
        self.save()
