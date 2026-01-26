# djangoapp/fidelidade/api/serializers/staff_redeem.py
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers


class StaffRedeemRequestSerializer(serializers.Serializer):
    # NEW
    q = serializers.CharField(required=False, allow_blank=True)

    # keep for backward compatibility
    user_id = serializers.IntegerField(required=False)

    # CHANGED: optional now
    fidelidade_id = serializers.IntegerField(required=False)

    pontos = serializers.DecimalField(
        max_digits=10,
        decimal_places=3,
        min_value=Decimal("0.001"),
    )
    code = serializers.CharField(max_length=50, required=False, allow_blank=True)

    def validate_code(self, value: str):
        v = (value or "").strip()
        return v or None

    def validate(self, attrs):
        q = (attrs.get("q") or "").strip()
        user_id = attrs.get("user_id")

        if not q and not user_id:
            raise serializers.ValidationError(
                {"non_field_errors": "Tens de enviar 'q' (lookup) ou 'user_id'."}
            )

        return attrs