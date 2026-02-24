# djangoapp/fidelidade/api/views/staff_loyalty_plans.py
from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_loyalty_plans import (
    StaffLoyaltyPlansResponseSerializer,
)
from djangoapp.fidelidade.models import LoyaltyPlan
from djangoapp.perfil.permissions import IsAcessoRestrito


class FidelidadeStaffLoyaltyPlansApiView(APIView):
    permission_classes = [IsAcessoRestrito]

    def get(self, request):
        qs = (
            LoyaltyPlan.objects
            .filter(is_active=True)
            .order_by("-priority", "kind", "title")
        )

        items = [
            {
                "code": p.code,
                "title": p.title,
                "kind": p.kind,
                "priority": p.priority,
            }
            for p in qs
            # English comment: You may choose to hide DEFAULT from manual assignment to prevent staff mistakes.
            if p.kind != LoyaltyPlan.Kind.DEFAULT
        ]

        ser = StaffLoyaltyPlansResponseSerializer({"items": items})
        return Response({"ok": True, "result": ser.data})