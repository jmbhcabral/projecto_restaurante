# djangoapp/fidelidade/api/serializers/staff_purchase.py
from __future__ import annotations

from decimal import Decimal

from rest_framework import serializers


class StaffPurchaseRequestSerializer(serializers.Serializer):
    # NEW: allow lookup by q (numero_cliente / email / telemovel)
    q = serializers.CharField(required=False, allow_blank=True)

    # keep for backward compatibility
    user_id = serializers.IntegerField(required=False)

    dados = serializers.CharField(required=False, allow_blank=True)  # QR raw string
    valor_compra = serializers.DecimalField(
        required=False,
        max_digits=10,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    fidelidade_id = serializers.IntegerField(required=False)

    def validate(self, attrs):
        q = (attrs.get("q") or "").strip()
        user_id = attrs.get("user_id")

        dados = (attrs.get("dados") or "").strip()
        valor = attrs.get("valor_compra")

        # Must provide q OR user_id
        if not q and not user_id:
            raise serializers.ValidationError(
                {"non_field_errors": "Tens de enviar 'q' (lookup) ou 'user_id'."}
            )

        # Must provide dados OR valor_compra (but not both)
        if not dados and valor is None:
            raise serializers.ValidationError(
                {"non_field_errors": "Tens de enviar 'dados' (QR) ou 'valor_compra' (manual)."}
            )
        if dados and valor is not None:
            raise serializers.ValidationError(
                {"non_field_errors": "Envia apenas um: 'dados' (QR) OU 'valor_compra' (manual)."}
            )

        return attrs