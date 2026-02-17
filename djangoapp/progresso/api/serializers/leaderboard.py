# djangoapp/progresso/api/serializers/leaderboard.py
from __future__ import annotations

from rest_framework import serializers


class LeaderboardMeSerializer(serializers.Serializer):
    period_kind = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    rank = serializers.IntegerField(allow_null=True)
    percentile = serializers.IntegerField(allow_null=True)
    total_cents = serializers.IntegerField()
    users_count = serializers.IntegerField()


class LeaderboardTopItemSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    rank = serializers.IntegerField()
    percentile = serializers.IntegerField()
    total_cents = serializers.IntegerField()


class LeaderboardTopSerializer(serializers.Serializer):
    period_kind = serializers.CharField()
    period_start = serializers.DateTimeField()
    period_end = serializers.DateTimeField()
    users_count = serializers.IntegerField()
    items = LeaderboardTopItemSerializer(many=True)