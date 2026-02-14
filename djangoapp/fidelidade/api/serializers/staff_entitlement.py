# djangoapp/fidelidade/api/serializers/staff_entitlement.py
from __future__ import annotations

from rest_framework import serializers

from djangoapp.fidelidade.models import LoyaltyPlan, UserEntitlement


class StaffAssignEntitlementRequestSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    plan_code = serializers.SlugField()
    proof_type = serializers.ChoiceField(
        choices=UserEntitlement.ProofType.choices,
        required=False,
    )
    proof_ref = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    # Optional override; otherwise computed by plan type
    valid_to = serializers.DateTimeField(required=False, allow_null=True)

    def validate_plan_code(self, value: str) -> str:
        value = value.strip()
        if not LoyaltyPlan.objects.filter(code=value, is_active=True).exists():
            raise serializers.ValidationError("Plano inválido ou inativo.")
        return value

    def validate(self, attrs):
        plan_code = attrs["plan_code"]
        plan = LoyaltyPlan.objects.get(code=plan_code)

        proof_type = attrs.get("proof_type")

        # If not provided, view will default to STAFF.
        if not proof_type:
            return attrs

        if plan.kind == LoyaltyPlan.Kind.DEFAULT:
            raise serializers.ValidationError({"plan_code": "Não atribuir planos do tipo DEFAULT manualmente."})

        if plan.kind == LoyaltyPlan.Kind.STUDENT:
            if proof_type == UserEntitlement.ProofType.PARTNER_CARD:
                raise serializers.ValidationError(
                    {"proof_type": "Para Student, usa school_card, staff, import ou other."}
                )

        if plan.kind == LoyaltyPlan.Kind.PARTNER:
            if proof_type == UserEntitlement.ProofType.SCHOOL_CARD:
                raise serializers.ValidationError(
                    {"proof_type": "Para Partner, usa partner_card, staff, import ou other."}
                )

        return attrs