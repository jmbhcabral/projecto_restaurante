# djangoapp/fidelidade/api/serializers/staff_user_lookup.py
from __future__ import annotations

from rest_framework import serializers


class StaffUserLookupResponseSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    nome = serializers.CharField(allow_blank=True)
    email = serializers.EmailField(allow_null=True)

    numero_cliente = serializers.CharField()
    fidelidade = serializers.DictField()

    # Source of truth
    saldo_total_milli = serializers.IntegerField()
    pontos_disponiveis_milli = serializers.IntegerField()
    pontos_indisponiveis_milli = serializers.IntegerField()

    # UI helpers
    saldo_total_display = serializers.CharField()
    pontos_disponiveis_display = serializers.CharField()
    pontos_indisponiveis_display = serializers.CharField()

    # Backward compatibility (existing clients)
    saldo_total = serializers.CharField()
    pontos_disponiveis = serializers.CharField()
    pontos_indisponiveis = serializers.CharField()

    # Loyalty
    loyalty = serializers.DictField()
