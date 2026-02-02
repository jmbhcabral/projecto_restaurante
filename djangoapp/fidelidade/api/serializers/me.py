# djangoapp/fidelidade/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers


class FidelidadeMeSummarySerializer(serializers.Serializer):
    # All fields are computed server-side
    fidelidade_id = serializers.IntegerField(allow_null=True)
    fidelidade_nome = serializers.CharField(allow_null=True)

    saldo_total = serializers.DecimalField(max_digits=10, decimal_places=3, coerce_to_string=False)
    pontos_disponiveis = serializers.DecimalField(max_digits=10, decimal_places=3, coerce_to_string=False)
    pontos_indisponiveis = serializers.DecimalField(max_digits=10, decimal_places=3, coerce_to_string=False)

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

    points_earned = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False)
    points_spent_rewards = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False)
    points_expired = serializers.DecimalField(max_digits=12, decimal_places=2, coerce_to_string=False)


class FidelidadeMeStatsSerializer(serializers.Serializer):
    fidelidade_id = serializers.IntegerField(allow_null=True)
    fidelidade_nome = serializers.CharField(allow_null=True)

    recent = FidelityScopeStatsSerializer()
    all = FidelityScopeStatsSerializer()