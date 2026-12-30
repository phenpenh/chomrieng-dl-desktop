from __future__ import annotations

import datetime


def _parse_hhmm_minutes(raw: str, fallback: int) -> int:
    text = (raw or "").strip()
    if ":" not in text:
        return fallback
    parts = text.split(":", 1)
    if len(parts) != 2:
        return fallback
    try:
        hh = int(parts[0])
        mm = int(parts[1])
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return hh * 60 + mm
    except ValueError:
        pass
    return fallback


def is_in_day_window(start_hhmm: str, end_hhmm: str, now_minutes: int) -> bool:
    """Return True if now_minutes (0..1439) falls inside [start, end), handling midnight wrap."""
    start_m = _parse_hhmm_minutes(start_hhmm, 8 * 60)
    end_m = _parse_hhmm_minutes(end_hhmm, 23 * 60)
    if start_m == end_m:
        return False
    if start_m < end_m:
        return start_m <= now_minutes < end_m
    return now_minutes >= start_m or now_minutes < end_m


def effective_speed_limit(
    base_limit: str,
    schedule_enabled: bool,
    day_limit: str,
    day_start: str = "08:00",
    day_end: str = "23:00",
    now_hhmm: str | None = None,
) -> str:
    """Resolve active speed limit: daytime throttle vs overnight full speed."""
    if not schedule_enabled:
        return (base_limit or "").strip()
    if now_hhmm is not None:
        now_m = _parse_hhmm_minutes(now_hhmm, 12 * 60)
    else:
        now = datetime.datetime.now()
        now_m = now.hour * 60 + now.minute
    if is_in_day_window(day_start, day_end, now_m):
        return (day_limit or base_limit or "").strip()
    return ""  # Full speed overnight
