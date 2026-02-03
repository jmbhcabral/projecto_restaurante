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

RULE_HANDLERS = {
    "signup": rules_module.rule_signup,
    "profile_completed": rules_module.rule_profile_completed,
    "purchase_count": rules_module.rule_purchase_count,
    "lifetime_spend_cents": rules_module.rule_lifetime_spend_cents,
    # "checkin_count": ... (quando implementares checkins de verdade)
}

# English comment: Only these rule types should respect starts_at/ends_at windows.
WINDOWED_RULE_TYPES = {"purchase_count", "lifetime_spend_cents"}


@transaction.atomic
def evaluate_user_progress(*, user) -> None:
    levels = list(AchievementLevel.objects.filter(is_active=True).order_by("order"))
    if not levels:
        return  # empty catalog is valid

    existing = {
        ua.level_id: ua
        for ua in UserAchievement.objects.select_for_update().filter(user=user, level__in=levels)
    }

    for lvl in levels:
        ua = existing.get(lvl.id)
        if not ua:
            ua = UserAchievement.objects.create(user=user, level=lvl, status=AchievementStatus.LOCKED)

        if ua.status == AchievementStatus.ACHIEVED:
            continue

        rule = lvl.rule or {}
        rule_type = (rule.get("type") or "").strip()
        handler = RULE_HANDLERS.get(rule_type)

        if not handler:
            ua.status = AchievementStatus.IN_PROGRESS
            ua.progress = 0
            ua.data = {"error": "unknown_rule_type", "rule_type": rule_type}
            ua.save(update_fields=["status", "progress", "data", "updated_at"])
            continue

        # English comment: For event-based rules, apply the time window configured in the level (starts_at/ends_at).
        if rule_type in WINDOWED_RULE_TYPES:
            window = {"starts_at": getattr(lvl, "starts_at", None), "ends_at": getattr(lvl, "ends_at", None)}
            result = handler(user=user, rule=rule, window=window)
        else:
            # English comment: signup/profile_completed are retroactive and do not use a time window.
            result = handler(user=user, rule=rule)

        first_time = result.achieved and not ua.achieved_at

        ua.status = AchievementStatus.ACHIEVED if result.achieved else AchievementStatus.IN_PROGRESS
        ua.progress = result.progress
        ua.data = result.data

        if result.achieved and not ua.achieved_at:
            ua.achieved_at = timezone.now()

        ua.save(update_fields=["status", "progress", "data", "achieved_at", "updated_at"])

        if first_time:
            reward = getattr(lvl, "reward", None)
            if reward and reward.is_active and reward.reward_type == "POINTS":
                grant_points_once(user=user, event_code=reward.event_code, points_milli=reward.points_milli)