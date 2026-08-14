from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def load_tz(name: str):
    for candidate in (name, "Europe/Kyiv", "Europe/Kiev", "UTC"):
        try:
            return ZoneInfo(candidate)
        except ZoneInfoNotFoundError:
            continue
    return ZoneInfo("UTC")


def should_send_daily(now: datetime, last_day: str | None, hour: int = 21) -> bool:
    """True once per calendar day after `hour`:00 in `now`'s timezone."""
    if now.tzinfo is None:
        raise ValueError("now must be timezone-aware")
    if now.hour < hour:
        return False
    today = now.date().isoformat()
    return last_day != today
