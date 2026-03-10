# djangoapp/fidelidade/api/views/staff_redeem.py
from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_redeem import (
    StaffRedeemRequestSerializer,
)
from djangoapp.fidelidade.api.utils import resolve_target_user
from djangoapp.fidelidade.services.redeem_service import (
    InsufficientPointsError,
    RedeemDuplicateError,
    redeem_points_staff,
)
from djangoapp.fidelidade.services.user_lookup_service import UserLookupNotFound
from djangoapp.perfil.permissions import IsAcessoRestrito


class FidelidadeStaffRedeemApiView(APIView):
    permission_classes = [IsAcessoRestrito]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "staff_redeem"

    def post(self, request):
        ser = StaffRedeemRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        q = (data.get("q") or "").strip() or None
        user_id = data.get("user_id")

        try:
            target_user = resolve_target_user(q=q, user_id=user_id)
        except UserLookupNotFound:
            target_user = None

        if not target_user:
            return Response(
                {"error": {"code": "USER_NOT_FOUND", "message": "User not found"}},
                status=status.HTTP_404_NOT_FOUND,
            )

        fidelidade_id = data.get("fidelidade_id")
        if not fidelidade_id:
            perfil = getattr(target_user, "perfil", None)
            tipo_fidelidade = getattr(perfil, "tipo_fidelidade", None) if perfil else None

            if not tipo_fidelidade:
                return Response(
                    {
                        "error": {
                            "code": "NO_FIDELIDADE",
                            "message": f"Cliente {getattr(perfil, 'numero_cliente', '')} não tem fidelidade atribuída.",
                        }
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            fidelidade_id = tipo_fidelidade.id

        try:
            movement = redeem_points_staff(
                utilizador=target_user,
                executed_by=request.user,
                fidelidade_id=fidelidade_id,
                pontos_milli=int(data["pontos_milli"]),
                code=data.get("code"),
            )
        except InsufficientPointsError as e:
            return Response(
                {"error": {"code": "INSUFFICIENT_POINTS", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except RedeemDuplicateError as e:
            return Response(
                {"error": {"code": "DUPLICATE_REDEEM", "message": str(e)}},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "ok": True,
                "movement_id": movement.id,
                "pontos_milli": movement.pontos_milli,
            },
            status=status.HTTP_201_CREATED,
        )