# djangoapp/progresso/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.progresso.models import AchievementLevel, UserAchievement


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


def build_me_payload(*, levels: list[AchievementLevel], achievements_by_level_id: dict[int, UserAchievement]):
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
    return {"levels": items}