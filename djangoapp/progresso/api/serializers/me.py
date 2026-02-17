# djangoapp/progresso/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.progresso.models import AchievementLevel, UserAchievement
from djangoapp.progresso.models.user_progress import UserProgress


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
                "data": getattr(ua, "data", {}),
            }
        )

    xp_total = int(getattr(user_progress, "xp_total", 0) or 0)
    level = int(getattr(user_progress, "level", 0) or 0)
    badge_code = str(getattr(user_progress, "badge_code", "") or "")

    return {
        "xp_total": xp_total,
        "level": level,
        "badge_code": badge_code,
        "levels": items,
    }