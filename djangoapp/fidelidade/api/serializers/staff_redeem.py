# djangoapp/fidelidade/api/serializers/staff_redeem.py
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers

from djangoapp.fidelidade.services.redeem_service import decimal_points_str_to_milli


class StaffRedeemRequestSerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    user_id = serializers.IntegerField(required=False)
    fidelidade_id = serializers.IntegerField(required=False)

    # New: integer milli-points (preferred)
    pontos_milli = serializers.IntegerField(required=False, min_value=1)

    # Legacy: decimal points (optional for backward compatibility)
    pontos = serializers.DecimalField(
        required=False,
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

        pontos_milli = attrs.get("pontos_milli")
        pontos = attrs.get("pontos")

        if pontos_milli is None and pontos is None:
            raise serializers.ValidationError(
                {"non_field_errors": "Tens de enviar 'pontos_milli' (preferido) ou 'pontos' (legacy)."}
            )

        if pontos_milli is not None and pontos is not None:
            raise serializers.ValidationError(
                {"non_field_errors": "Envia apenas um: 'pontos_milli' OU 'pontos'."}
            )

        # Normalize to pontos_milli for the service layer
        if pontos_milli is None:
            # pontos is Decimal -> convert to milli int safely
            attrs["pontos_milli"] = decimal_points_str_to_milli(str(pontos))

        return attrs