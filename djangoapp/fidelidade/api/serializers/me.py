# djangoapp/fidelidade/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers


class FidelidadeMeSummarySerializer(serializers.Serializer):
    # Identity
    fidelidade_id = serializers.IntegerField(allow_null=True)
    fidelidade_nome = serializers.CharField(allow_null=True)

    # Source of truth (milli-points)
    saldo_total_milli = serializers.IntegerField()
    pontos_disponiveis_milli = serializers.IntegerField()
    pontos_indisponiveis_milli = serializers.IntegerField()

    # UI helpers (PT formatting already applied server-side)
    saldo_total = serializers.CharField()
    pontos_disponiveis = serializers.CharField()
    pontos_indisponiveis = serializers.CharField()

    dias_para_expirar = serializers.IntegerField(allow_null=True)
    data_expiracao = serializers.DateField(allow_null=True)

    ultima_visita = serializers.DateTimeField(allow_null=True)


class FidelityScopeStatsSerializer(serializers.Serializer):
    scope = serializers.CharField()
    range_days = serializers.IntegerField(allow_null=True)
    since = serializers.DateTimeField(allow_null=True)
    until = serializers.DateTimeField()

    visits = serializers.IntegerField()
    rewards_count = serializers.IntegerField()
    last_visit = serializers.DateTimeField(allow_null=True)

    # Source of truth (milli-points)
    points_earned_milli = serializers.IntegerField()
    points_spent_rewards_milli = serializers.IntegerField()
    points_expired_milli = serializers.IntegerField()

    # UI helpers
    points_earned = serializers.CharField()
    points_spent_rewards = serializers.CharField()
    points_expired = serializers.CharField()


class FidelidadeMeStatsSerializer(serializers.Serializer):
    fidelidade_id = serializers.IntegerField(allow_null=True)
    fidelidade_nome = serializers.CharField(allow_null=True)

    recent = FidelityScopeStatsSerializer()
    all = FidelityScopeStatsSerializer()