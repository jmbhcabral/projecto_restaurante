# djangoapp/fidelidade/api/serializers/movements.py
from __future__ import annotations

from rest_framework import serializers


class MovimentoPontosItemSerializer(serializers.Serializer):
    data = serializers.DateTimeField()
    tipo = serializers.CharField()
    pontos = serializers.CharField()
    cor = serializers.CharField()
    disponivel_amanha = serializers.BooleanField()
    expirado = serializers.BooleanField()

    source = serializers.CharField(required=False, allow_null=True)
    executed_by = serializers.CharField(required=False, allow_null=True)
    executed_by_id = serializers.IntegerField(required=False, allow_null=True)
    is_legacy = serializers.BooleanField(required=False)
    code = serializers.CharField(required=False, allow_null=True)
    movement_id = serializers.IntegerField(required=False)
    fidelidade_id = serializers.IntegerField(required=False)