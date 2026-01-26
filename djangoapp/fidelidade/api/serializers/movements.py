# djangoapp/fidelidade/api/serializers/movements.py
from __future__ import annotations

from rest_framework import serializers


class MovimentoPontosItemSerializer(serializers.Serializer):
    data = serializers.CharField()
    tipo = serializers.CharField()
    pontos = serializers.CharField()  # because you sometimes prefix with "-"
    cor = serializers.CharField()
    disponivel_amanha = serializers.BooleanField()
    expirado = serializers.BooleanField()