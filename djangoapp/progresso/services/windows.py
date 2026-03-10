# djangoapp/progresso/services/windows.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.utils import timezone


@dataclass(frozen=True)
class TimeWindow:
    starts_at: datetime | None
    ends_at: datetime | None


def resolve_window(kind: str, now: datetime | None = None) -> TimeWindow:
    now = now or timezone.now()
    kind = (kind or "").strip().lower()

    if kind == "day":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        return TimeWindow(start, end)

    if kind == "week":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        start = start - timedelta(days=start.weekday())
        end = start + timedelta(days=7)
        return TimeWindow(start, end)

    if kind == "month":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)
        return TimeWindow(start, end)

    if kind == "year":
        start = now.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
        end = start.replace(year=start.year + 1)
        return TimeWindow(start, end)

    return TimeWindow(None, None)


def resolve_window_from_rule(rule: dict, fallback_starts_at, fallback_ends_at) -> TimeWindow:
    window = rule.get("window") or {}
    kind = (window.get("kind") or "").strip().lower()

    if kind:
        return resolve_window(kind)

    # fallback to admin-configured dates
    return TimeWindow(fallback_starts_at, fallback_ends_at)


def period_key(kind: str, now: datetime | None = None) -> str | None:
    now = now or timezone.now()
    kind = (kind or "").strip().lower()

    if not kind:
        return None

    if kind == "day":
        return now.date().isoformat()

    if kind == "week":
        iso = now.isocalendar()
        return f"{iso.year:04d}-W{iso.week:02d}"

    if kind == "month":
        return f"{now.year:04d}-{now.month:02d}"

    if kind == "year":
        return f"{now.year:04d}"

    return None