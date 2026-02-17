# djangoapp/progresso/services/engine.py
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from djangoapp.progresso.models import (
    AchievementLevel,
    AchievementStatus,
    UserAchievement,
)
from djangoapp.progresso.services import rules as rules_module
from djangoapp.progresso.services.reward_grants import grant_points_once
from djangoapp.progresso.services.windows import period_key, resolve_window_from_rule

RULE_HANDLERS = {
    "signup": rules_module.rule_signup,
    "purchase_count": rules_module.rule_purchase_count,
    "lifetime_spend_cents": rules_module.rule_lifetime_spend_cents,
    "distinct_purchase_days": rules_module.rule_distinct_purchase_days,
    "lunch_and_dinner_same_day": rules_module.rule_lunch_and_dinner_same_day,
}

# Only these rule types should respect starts_at/ends_at windows.
WINDOWED_RULE_TYPES = {
    "purchase_count",
    "lifetime_spend_cents",
    "distinct_purchase_days",
    "lunch_and_dinner_same_day",
}


def _repeat_kind(rule: dict) -> str:
    rep = rule.get("repeat") or {}
    return (rep.get("kind") or "").strip().lower()


@transaction.atomic
def evaluate_user_progress(*, user) -> None:
    levels = list(AchievementLevel.objects.filter(is_active=True).order_by("order"))
    if not levels:
        return  # empty catalog is valid

    existing = {
        ua.level_id: ua
        for ua in UserAchievement.objects.select_for_update().filter(user=user, level__in=levels)
    }

    now = timezone.now()

    for lvl in levels:
        ua = existing.get(lvl.id)
        if not ua:
            ua = UserAchievement.objects.create(user=user, level=lvl, status=AchievementStatus.LOCKED)

        rule = lvl.rule or {}
        rule_type = (rule.get("type") or "").strip()
        handler = RULE_HANDLERS.get(rule_type)

        if not handler:
            ua.status = AchievementStatus.IN_PROGRESS
            ua.progress = 0
            ua.data = {"error": "unknown_rule_type", "rule_type": rule_type}
            ua.save(update_fields=["status", "progress", "data", "updated_at"])
            continue

        repeat_kind = _repeat_kind(rule)
        repeat_key = period_key(repeat_kind, now=now) if repeat_kind else None

        # If repeatable: once achieved, skip only for the same period.
        # When the period changes, reset.
        if ua.status == AchievementStatus.ACHIEVED and repeat_kind:
            last_key = str((ua.data or {}).get("last_repeat_key") or "")
            if last_key == str(repeat_key):
                continue

            ua.status = AchievementStatus.LOCKED
            ua.progress = 0
            ua.achieved_at = None
            ua.save(update_fields=["status", "progress", "achieved_at", "updated_at"])

        # If not repeatable: achieved forever
        if ua.status == AchievementStatus.ACHIEVED and not repeat_kind:
            continue

        # Apply time window from rule.window.kind or fallback to lvl starts_at/ends_at
        window = None
        if rule_type in WINDOWED_RULE_TYPES:
            tw = resolve_window_from_rule(
                rule=rule,
                fallback_starts_at=getattr(lvl, "starts_at", None),
                fallback_ends_at=getattr(lvl, "ends_at", None),
            )
            window = {"starts_at": tw.starts_at, "ends_at": tw.ends_at}

        try:
            result = handler(user=user, rule=rule, window=window)
        except TypeError:
            result = handler(user=user, rule=rule)

        first_time = result.achieved and not ua.achieved_at

        ua.status = AchievementStatus.ACHIEVED if result.achieved else AchievementStatus.IN_PROGRESS
        ua.progress = result.progress
        ua.data = result.data or {}

        if result.achieved and not ua.achieved_at:
            ua.achieved_at = now

        # Stamp repeat info on completion
        if result.achieved and repeat_kind and repeat_key:
            ua.data = {**(ua.data or {}), "repeat_kind": repeat_kind, "last_repeat_key": str(repeat_key)}

        ua.save(update_fields=["status", "progress", "data", "achieved_at", "updated_at"])

        # Reward (idempotent per period when repeat is enabled)
        if first_time:
            reward = getattr(lvl, "reward", None)
            if reward and reward.is_active and reward.reward_type == "POINTS":
                event_code = (reward.event_code or "").strip()
                if repeat_kind and repeat_key:
                    event_code = f"{event_code}:{repeat_key}"
                grant_points_once(user=user, event_code=event_code, points_milli=reward.points_milli)