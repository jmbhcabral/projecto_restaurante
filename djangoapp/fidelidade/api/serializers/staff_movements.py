# djangoapp/fidelidade/api/serializers/staff_movements.py
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from rest_framework import serializers


def _decimal_points_to_milli(value: Decimal) -> int:
    # English comment: Convert Decimal points (3dp) -> milli int safely.
    d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


class StaffMovementsQuerySerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    user_id = serializers.IntegerField(required=False)

    fidelidade_id = serializers.IntegerField(required=False, min_value=1)

    # Filters
    source = serializers.ChoiceField(
        required=False,
        choices=["STAFF", "SYSTEM", "USER", "ADMIN"],
    )
    tipo = serializers.ChoiceField(
        required=False,
        choices=["CREDITO", "DEBITO_RES", "DEBITO_EXP", "AJUSTE"],
    )
    date_from = serializers.DateField(required=False)
    date_to = serializers.DateField(required=False)

    # NEW: milli-points filters (recommended)
    min_pontos_milli = serializers.IntegerField(required=False, min_value=0)
    max_pontos_milli = serializers.IntegerField(required=False, min_value=0)

    # Backward compatibility (optional): accept Decimal too
    min_pontos = serializers.DecimalField(required=False, max_digits=10, decimal_places=3)
    max_pontos = serializers.DecimalField(required=False, max_digits=10, decimal_places=3)

    # Pagination
    page = serializers.IntegerField(required=False, min_value=1, default=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100, default=25)

    def validate(self, attrs):
        q = (attrs.get("q") or "").strip()
        user_id = attrs.get("user_id")

        if not q and not user_id:
            raise serializers.ValidationError(
                {"non_field_errors": "Tens de enviar 'q' (lookup) ou 'user_id'."}
            )

        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")
        if date_from and date_to and date_from > date_to:
            raise serializers.ValidationError(
                {"non_field_errors": "'date_from' não pode ser maior do que 'date_to'."}
            )

        # Normalize lookup
        attrs["q"] = q or None

        # Normalize milli filters: allow either milli or decimal, but prefer milli
        min_milli = attrs.get("min_pontos_milli")
        max_milli = attrs.get("max_pontos_milli")

        if min_milli is None and attrs.get("min_pontos") is not None:
            attrs["min_pontos_milli"] = _decimal_points_to_milli(attrs["min_pontos"])
        if max_milli is None and attrs.get("max_pontos") is not None:
            attrs["max_pontos_milli"] = _decimal_points_to_milli(attrs["max_pontos"])

        # Consistency check
        min_milli = attrs.get("min_pontos_milli")
        max_milli = attrs.get("max_pontos_milli")
        if min_milli is not None and max_milli is not None and min_milli > max_milli:
            raise serializers.ValidationError(
                {"non_field_errors": "'min_pontos' não pode ser maior do que 'max_pontos'."}
            )

        return attrs