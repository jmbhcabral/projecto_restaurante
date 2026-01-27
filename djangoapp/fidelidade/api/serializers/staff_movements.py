# djangoapp/fidelidade/api/serializers/staff_movements.py
from __future__ import annotations

from rest_framework import serializers


class StaffMovementsQuerySerializer(serializers.Serializer):
    q = serializers.CharField(required=False, allow_blank=True)
    user_id = serializers.IntegerField(required=False)

    fidelidade_id = serializers.IntegerField(required=False)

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

        attrs["q"] = q or None
        return attrs