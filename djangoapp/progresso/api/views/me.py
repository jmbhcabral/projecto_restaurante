# djangoapp/progresso/api/views/me.py
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.progresso.api.serializers.me import build_me_payload
from djangoapp.progresso.models import AchievementLevel, UserAchievement
from djangoapp.progresso.models.user_progress import UserProgress
from djangoapp.progresso.services.engine import evaluate_user_progress


class ProgressoMeApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Evaluate on read to keep achievement status fresh.
        evaluate_user_progress(user=request.user)

        levels = list(AchievementLevel.objects.filter(is_active=True).select_related("reward").order_by("order"))
        achievements = list(
            UserAchievement.objects.filter(user=request.user, level__in=levels).select_related("level")
        )
        by_level_id = {a.level_id: a for a in achievements}

        user_progress = UserProgress.objects.filter(user=request.user).only("xp_total", "level", "badge_code").first()

        payload = build_me_payload(
            levels=levels,
            achievements_by_level_id=by_level_id,
            user_progress=user_progress,
        )
        return Response(payload)