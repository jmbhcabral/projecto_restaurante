# djangoapp/fidelidade/api/views/staff_purchase.py
from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_purchase import (
    StaffPurchaseRequestSerializer,
)
from djangoapp.fidelidade.api.utils import resolve_target_user
from djangoapp.fidelidade.services.purchase_service import (
    NoFidelidadeError,
    PurchaseDuplicateError,
    PurchaseInvalidQRError,
    register_purchase_staff,
)
from djangoapp.fidelidade.services.user_lookup_service import UserLookupNotFound
from djangoapp.perfil.permissions import IsAcessoRestrito
from djangoapp.utils.notifications import send_push_notification


class FidelidadeStaffPurchaseApiView(APIView):
    """
    API para registar uma compra

    Request:
    POST /api/fidelidade/staff/purchase/
    {
        "q": "1234567890",
        "user_id": 1,
        "dados": "1234567890",
        "valor_compra": 100,
        "fidelidade_id": 1
    }

    Response:
    {
        "ok": True,
        "movement_id": 1,
        "pontos_adicionados": 100,
        "valor_compra": 100,
        "fidelidade_id": 1,
        "code": "1234567890"
    }
    """
    permission_classes = [IsAcessoRestrito]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "staff_purchase"

    def post(self, request):
        ser = StaffPurchaseRequestSerializer(data=request.data)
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

        try:
            result = register_purchase_staff(
                target_user=target_user,
                executed_by=request.user,
                dados=(data.get("dados") or "").strip() or None,
                valor_compra=data.get("valor_compra"),
                fidelidade_id=data.get("fidelidade_id"),
            )
        except NoFidelidadeError as e:
            return Response(
                {"error": {"code": "NO_FIDELIDADE", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PurchaseInvalidQRError as e:
            return Response(
                {"error": {"code": "INVALID_QR", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PurchaseDuplicateError as e:
            return Response(
                {"error": {"code": "DUPLICATE_PURCHASE", "message": str(e)}},
                status=status.HTTP_409_CONFLICT,
            )

        try:
            send_push_notification(
                user=target_user,
                title="Compra registada",
                body=f"Compra registada com sucesso. Adicionou {result.pontos_adicionados} pontos.",
            )
        except Exception:
            pass

        return Response(
            {
                "ok": True,
                "movement_id": result.movement_id,
                "pontos_adicionados": str(result.pontos_adicionados),
                "valor_compra": str(result.valor_compra),
                "fidelidade_id": result.fidelidade_id,
                "code": result.code,
            },
            status=status.HTTP_201_CREATED,
        )