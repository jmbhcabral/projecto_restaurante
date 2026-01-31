# djangoapp/fidelidade/api/serializers/me.py
from __future__ import annotations

from rest_framework import serializers


class FidelidadeMeSummarySerializer(serializers.Serializer):
    # All fields are computed server-side
    fidelidade_id = serializers.IntegerField(allow_null=True)
    fidelidade_nome = serializers.CharField(allow_null=True)

    saldo_total = serializers.DecimalField(max_digits=10, decimal_places=3)
    pontos_disponiveis = serializers.DecimalField(max_digits=10, decimal_places=3)
    pontos_indisponiveis = serializers.DecimalField(max_digits=10, decimal_places=3)

    dias_para_expirar = serializers.IntegerField(allow_null=True)
    data_expiracao = serializers.DateField(allow_null=True)

class FidelidadeMeStatsSerializer(serializers.Serializer):
    range_days = serializers.IntegerField()
    since = serializers.DateTimeField()
    until = serializers.DateTimeField()

    points_earned = serializers.DecimalField(max_digits=12, decimal_places=2)
    points_spent = serializers.DecimalField(max_digits=12, decimal_places=2)

    visits = serializers.IntegerField()
    last_visit = serializers.DateTimeField(allow_null=True)