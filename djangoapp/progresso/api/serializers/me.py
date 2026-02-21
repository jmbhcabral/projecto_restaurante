# djangoapp/progresso/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.progresso.models import AchievementLevel, UserAchievement
from djangoapp.progresso.models.user_progress import UserProgress
from djangoapp.progresso.services.levels import level_progress_to_next


class ProgressLevelItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField()
    order = serializers.IntegerField()
    title = serializers.CharField()
    description = serializers.CharField()
    is_active = serializers.BooleanField()
    starts_at = serializers.DateTimeField(allow_null=True)
    ends_at = serializers.DateTimeField(allow_null=True)

    status = serializers.CharField()
    progress = serializers.IntegerField()
    achieved_at = serializers.DateTimeField(allow_null=True)
    data = serializers.DictField()


class ProgressMeSerializer(serializers.Serializer):
    xp_total = serializers.IntegerField()
    level = serializers.IntegerField()
    badge_code = serializers.CharField()

    # Level progression (for FE summary progress bar)
    next_level = serializers.IntegerField()
    next_level_xp_total = serializers.IntegerField()
    xp_to_next = serializers.IntegerField()
    level_progress_percent = serializers.IntegerField()

    levels = ProgressLevelItemSerializer(many=True)


def build_me_payload(
    *,
    levels: list[AchievementLevel],
    achievements_by_level_id: dict[int, UserAchievement],
    user_progress: UserProgress | None,
):
    items = []
    for lvl in levels:
        ua = achievements_by_level_id.get(lvl.id)

        # Deterministic reward keys (always present).
        reward = getattr(lvl, "reward", None)

        reward_type = ""
        reward_event_code = ""
        reward_points_milli = 0

        if reward and getattr(reward, "is_active", False):
            reward_type = str(getattr(reward, "reward_type", "") or "")
            reward_event_code = str(getattr(reward, "event_code", "") or "")
            reward_points_milli = int(getattr(reward, "points_milli", 0) or 0)

        # Badge mapping comes from level.meta.badge (seed catalog).
        meta = getattr(lvl, "meta", {}) or {}
        badge_code = str(meta.get("badge") or "")

        ua_data = getattr(ua, "data", {}) or {}

        # Merge into ua.data to keep FE reading only lvl.data.*
        merged_data = {
            **ua_data,
            "badge_code": badge_code,
            "reward_type": reward_type,
            "reward_event_code": reward_event_code,
            "reward_points_milli": reward_points_milli,
        }

        items.append(
            {
                "id": lvl.id,
                "code": lvl.code,
                "order": lvl.order,
                "title": lvl.title,
                "description": lvl.description,
                "is_active": lvl.is_active,
                "starts_at": getattr(lvl, "starts_at", None),
                "ends_at": getattr(lvl, "ends_at", None),
                "status": getattr(ua, "status", "locked"),
                "progress": getattr(ua, "progress", 0),
                "achieved_at": getattr(ua, "achieved_at", None),
                "data": merged_data,
            }
        )

    xp_total = int(getattr(user_progress, "xp_total", 0) or 0)
    level = int(getattr(user_progress, "level", 0) or 0)
    badge_code = str(getattr(user_progress, "badge_code", "") or "")

    # Derived fields for progress to next level.
    lvl_prog = level_progress_to_next(xp_total)

    # Keep compatibility with persisted level while ensuring it's not behind.
    level = max(level, int(lvl_prog["level"]))

    return {
        "xp_total": xp_total,
        "level": level,
        "badge_code": badge_code,
        "next_level": int(lvl_prog["next_level"]),
        "next_level_xp_total": int(lvl_prog["next_level_xp_total"]),
        "xp_to_next": int(lvl_prog["xp_to_next"]),
        "level_progress_percent": int(lvl_prog["level_progress_percent"]),
        "levels": items,
    }