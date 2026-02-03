# djangoapp/progresso/api/views/me.py

from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.progresso.api.serializers.me import build_me_payload
from djangoapp.progresso.models import AchievementLevel, UserAchievement
from djangoapp.progresso.services.engine import evaluate_user_progress


class ProgressoMeApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Optionally evaluate on read to keep data fresh.
        evaluate_user_progress(user=request.user)

        levels = list(AchievementLevel.objects.filter(is_active=True).order_by("order"))
        achievements = list(
            UserAchievement.objects.filter(user=request.user, level__in=levels).select_related("level")
        )
        by_level_id = {a.level_id: a for a in achievements}

        payload = build_me_payload(levels=levels, achievements_by_level_id=by_level_id)
        return Response(payload)