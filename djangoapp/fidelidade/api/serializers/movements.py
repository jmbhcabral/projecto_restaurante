# djangoapp/fidelidade/api/serializers/movements.py
from __future__ import annotations

from rest_framework import serializers


class MovimentoPontosItemSerializer(serializers.Serializer):
    data = serializers.DateTimeField()
    tipo = serializers.CharField()

    # UI display (e.g. "1,990" or "-0,500")
    pontos = serializers.CharField()

    # Machine-friendly (signed milli-points)
    pontos_milli = serializers.IntegerField(required=False)

    cor = serializers.CharField()
    disponivel_amanha = serializers.BooleanField()
    expirado = serializers.BooleanField()

    # Audit / traceability
    source = serializers.CharField(required=False, allow_null=True)
    executed_by = serializers.CharField(required=False, allow_null=True)
    executed_by_id = serializers.IntegerField(required=False, allow_null=True)
    is_legacy = serializers.BooleanField(required=False)
    code = serializers.CharField(required=False, allow_null=True)
    movement_id = serializers.IntegerField(required=False)
    fidelidade_id = serializers.IntegerField(required=False)

    # Origin (what caused the movement) derived from `code`.
    origin_key = serializers.CharField(required=False, allow_null=True)
    origin_ref = serializers.CharField(required=False, allow_null=True)
    origin_meta = serializers.JSONField(required=False)
    
    # Purchase snapshot (optional)
    purchase_total_cents = serializers.IntegerField(required=False, allow_null=True)
    purchase_currency = serializers.CharField(required=False, allow_null=True)
