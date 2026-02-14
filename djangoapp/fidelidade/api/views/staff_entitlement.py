# djangoapp/fidelidade/api/views/staff_entitlement.py
from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_entitlement import (
    StaffAssignEntitlementRequestSerializer,
)
from djangoapp.fidelidade.models import UserEntitlement
from djangoapp.fidelidade.services.entitlement_service import assign_entitlement
from djangoapp.perfil.permissions import IsAcessoRestrito


class FidelidadeStaffAssignEntitlementApiView(APIView):
    permission_classes = [IsAcessoRestrito]

    def post(self, request):
        ser = StaffAssignEntitlementRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        plan_code = ser.validated_data["plan_code"]
        proof_type = ser.validated_data.get("proof_type") or UserEntitlement.ProofType.STAFF
        proof_ref = ser.validated_data.get("proof_ref")
        valid_to = ser.validated_data.get("valid_to")

        result = assign_entitlement(
            user_id=ser.validated_data["user_id"],
            plan_code=plan_code,
            approved_by=request.user,
            proof_type=proof_type,
            proof_ref=proof_ref,
            valid_to=valid_to,
        )

        ent = result.entitlement
        return Response(
            {
                "ok": True,
                "entitlement": {
                    "id": ent.id,
                    "user_id": ent.user_id,
                    "plan_code": ent.plan.code,
                    "plan_kind": ent.plan.kind,
                    "status": ent.status,
                    "valid_from": ent.valid_from,
                    "valid_to": ent.valid_to,
                    "proof_type": ent.proof_type,
                    "proof_ref": ent.proof_ref,
                    "approved_by": ent.approved_by_id,
                },
            }
        )