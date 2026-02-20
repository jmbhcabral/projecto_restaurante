# djangoapp/progresso/services/rules.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import time
from typing import Any, TypedDict

from django.db.models import Sum
from django.db.models.functions import TruncDate
from django.db.models.query import QuerySet
from django.utils import timezone

from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos

# Minimum eligible cents for progress (7,00€).
MIN_ELIGIBLE_CENTS_FOR_PROGRESS = 700


class Window(TypedDict, total=False):
    # Optional time window applied to event-based rules.
    starts_at: Any  # datetime | None
    ends_at: Any  # datetime | None


@dataclass(frozen=True)
class RuleResult:
    achieved: bool
    progress: int
    data: dict[str, Any]


def _norm_str(value: Any) -> str:
    return (value or "").strip()


def _with_objective(
    data: dict[str, Any],
    *,
    current: int,
    target: int,
    unit: str,
) -> dict[str, Any]:
    # English comment: Standardize objective fields for FE: current/target/unit.
    return {**(data or {}), "current": int(current), "target": int(target), "unit": str(unit)}


def _apply_window(qs: QuerySet, window: Window | None) -> QuerySet:
    # Apply optional time filters for event-based rules.
    if not window:
        return qs

    starts_at = window.get("starts_at")
    ends_at = window.get("ends_at")

    if starts_at:
        qs = qs.filter(criado_em__gte=starts_at)
    if ends_at:
        qs = qs.filter(criado_em__lt=ends_at)

    return qs


def rule_signup(*, user, rule: dict[str, Any]) -> RuleResult:
    data: dict[str, Any] = {}
    data = _with_objective(data, current=1, target=1, unit="steps")
    return RuleResult(achieved=True, progress=100, data=data)


def _eligible_purchase_qs(user, window: Window | None):
    # Purchases are CREDIT movements with purchase_total_cents and PURCHASE: code prefix.
    qs = MovimentoPontos.objects.filter(
        utilizador=user,
        status=MovimentoPontos.Status.CONFIRMADO,
        tipo=MovimentoPontos.Tipo.CREDITO,
        purchase_total_cents__isnull=False,
        purchase_total_cents__gte=MIN_ELIGIBLE_CENTS_FOR_PROGRESS,
        code__startswith="PURCHASE:",
    )
    return _apply_window(qs, window)


def rule_distinct_purchase_days(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    min_days = int(rule.get("min_days", 1))
    min_days = max(1, min_days)

    tz = timezone.get_current_timezone()

    qs = _eligible_purchase_qs(user, window).annotate(day=TruncDate("criado_em", tzinfo=tz))
    days = qs.values("day").distinct().count()

    achieved = days >= min_days
    progress = 100 if achieved else int((days / min_days) * 100)
    progress = max(0, min(100, progress))

    data: dict[str, Any] = {"days": days, "min_days": min_days}
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    data = _with_objective(data, current=days, target=min_days, unit="days")

    return RuleResult(achieved=achieved, progress=progress, data=data)


def _parse_hhmm(value: Any, default: time) -> time:
    raw = (value or "").strip()
    if not raw:
        return default
    try:
        hh, mm = raw.split(":")
        return time(hour=int(hh), minute=int(mm))
    except Exception:
        return default


def rule_lunch_and_dinner_same_day(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    tz = timezone.get_current_timezone()

    lunch_start = _parse_hhmm(rule.get("lunch_start"), time(11, 0))
    lunch_end = _parse_hhmm(rule.get("lunch_end"), time(15, 59))
    dinner_start = _parse_hhmm(rule.get("dinner_start"), time(18, 0))
    dinner_end = _parse_hhmm(rule.get("dinner_end"), time(22, 59))

    base = _eligible_purchase_qs(user, window).annotate(day=TruncDate("criado_em", tzinfo=tz))

    lunch_days = (
        base.filter(criado_em__time__gte=lunch_start, criado_em__time__lte=lunch_end)
        .values("day")
        .distinct()
    )
    dinner_days = (
        base.filter(criado_em__time__gte=dinner_start, criado_em__time__lte=dinner_end)
        .values("day")
        .distinct()
    )

    lunch_set = {row["day"] for row in lunch_days}
    dinner_set = {row["day"] for row in dinner_days}
    both = sorted(lunch_set.intersection(dinner_set))

    achieved = len(both) > 0

    # Partial progress: 0 (none), 50 (only lunch or only dinner), 100 (both same day)
    if achieved:
        progress = 100
    elif lunch_set or dinner_set:
        progress = 50
    else:
        progress = 0

    data: dict[str, Any] = {
        "matched_days": [str(d) for d in both][:10],
        "lunch_days": len(lunch_set),
        "dinner_days": len(dinner_set),
        "lunch_start": lunch_start.strftime("%H:%M"),
        "lunch_end": lunch_end.strftime("%H:%M"),
        "dinner_start": dinner_start.strftime("%H:%M"),
        "dinner_end": dinner_end.strftime("%H:%M"),
    }
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    # English comment:
    # Objective: 0/2 (none), 1/2 (has lunch or dinner), 2/2 (lunch+dinner same day).
    if achieved:
        current = 2
    elif lunch_set or dinner_set:
        current = 1
    else:
        current = 0

    data = _with_objective(data, current=current, target=2, unit="meals")

    return RuleResult(achieved=achieved, progress=progress, data=data)


def rule_purchase_count(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    min_count = int(rule.get("min", 1))
    min_count = max(1, min_count)

    count = _eligible_purchase_qs(user, window).values("code").distinct().count()

    achieved = count >= min_count
    progress = 100 if achieved else int((count / min_count) * 100)
    progress = max(0, min(100, progress))

    data: dict[str, Any] = {"count": count, "min": min_count}
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    data = _with_objective(data, current=count, target=min_count, unit="purchases")

    return RuleResult(achieved=achieved, progress=progress, data=data)


def rule_lifetime_spend_cents(*, user, rule: dict[str, Any], window: Window | None = None) -> RuleResult:
    min_cents = int(rule.get("min_cents", 1000))  # default 10€
    min_cents = max(1, min_cents)

    agg = _eligible_purchase_qs(user, window).aggregate(total=Sum("purchase_total_cents"))
    total = int(agg["total"] or 0)

    achieved = total >= min_cents
    progress = 100 if achieved else int((total / min_cents) * 100)
    progress = max(0, min(100, progress))

    data: dict[str, Any] = {"total_cents": total, "min_cents": min_cents}
    if window and window.get("starts_at"):
        data["starts_at"] = str(window.get("starts_at"))
    if window and window.get("ends_at"):
        data["ends_at"] = str(window.get("ends_at"))

    data = _with_objective(data, current=total, target=min_cents, unit="cents")

    return RuleResult(achieved=achieved, progress=progress, data=data)