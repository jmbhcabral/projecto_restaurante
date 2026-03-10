# djangoapp/progresso/api/views/leaderboard.py
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.progresso.services.leaderboard import get_top, get_user_rank


class LeaderboardMeApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        period = (request.query_params.get("period") or "month").strip().lower()
        if period not in {"week", "month", "year"}:
            period = "month"

        payload = get_user_rank(user=request.user, period_kind=period, eligible_min_cents=0)
        return Response(payload)


class LeaderboardTopApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        period = (request.query_params.get("period") or "month").strip().lower()
        if period not in {"week", "month", "year"}:
            period = "month"

        try:
            limit = int(request.query_params.get("limit") or 10)
        except Exception:
            limit = 10

        payload = get_top(period_kind=period, limit=limit, eligible_min_cents=0)
        return Response(payload)