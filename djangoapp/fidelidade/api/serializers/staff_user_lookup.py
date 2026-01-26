# djangoapp/fidelidade/api/serializers/staff_user_lookup.py
from __future__ import annotations

from rest_framework import serializers


class StaffUserLookupResponseSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    nome = serializers.CharField(allow_blank=True)
    email = serializers.EmailField(allow_null=True)

    numero_cliente = serializers.CharField()
    fidelidade = serializers.DictField()

    saldo_total = serializers.CharField()
    pontos_disponiveis = serializers.CharField()
    pontos_indisponiveis = serializers.CharField()