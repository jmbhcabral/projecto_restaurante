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
    PurchaseInvalidValorCompraError,
    register_purchase_staff,
)
from djangoapp.fidelidade.services.user_lookup_service import UserLookupNotFound
from djangoapp.perfil.permissions import IsAcessoRestrito
from djangoapp.progresso.services.engine import evaluate_user_progress
from djangoapp.utils.notifications import send_push_notification


def _format_milli_points_pt(milli: int) -> str:
    # English comment: Format milli points as "X,YYY" (PT) without floats.
    sign = "-" if milli < 0 else ""
    abs_m = abs(int(milli))
    whole = abs_m // 1000
    frac = abs_m % 1000
    return f"{sign}{whole},{frac:03d}"


class FidelidadeStaffPurchaseApiView(APIView):
    """
    API para registar uma compra (milli-pontos + cents snapshot)

    POST /api/fidelidade/staff/purchase/
    {
        "q": "1234567890",
        "user_id": 1,
        "dados": "...QR raw...",
        "valor_compra": 19.90,
        "fidelidade_id": 1
    }

    Response:
    {
        "ok": true,
        "movement_id": 1,
        "pontos_milli": 1990,
        "pontos": "1,990",
        "purchase_total_cents": 1990,
        "valor_compra": "19.90",
        "fidelidade_id": 1,
        "code": "PURCHASE:..."
    }
    """
    permission_classes = [IsAcessoRestrito]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "staff_purchase"

    def post(self, request):
        ser = StaffPurchaseRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data

        # If you applied the serializer normalization, these are already clean:
        q = data.get("q")  # str | None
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
                dados=data.get("dados"),  # already None or str
                valor_compra=data.get("valor_compra"),
                fidelidade_id=data.get("fidelidade_id"),
            )
            evaluate_user_progress(user=target_user)
        except NoFidelidadeError as e:
            return Response(
                {"error": {"code": "NO_FIDELIDADE", "message": str(e)}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PurchaseInvalidValorCompraError as e:
            return Response(
                {"error": {"code": "INVALID_AMOUNT", "message": str(e)}},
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

        pontos_display = _format_milli_points_pt(result.pontos_milli)

        try:
            send_push_notification(
                user=target_user,
                title="Compra registada",
                body=f"Compra registada com sucesso. Adicionou {pontos_display} pontos.",
            )
        except Exception:
            pass

        return Response(
            {
                "ok": True,
                "movement_id": result.movement_id,
                "pontos_milli": result.pontos_milli,
                "pontos": pontos_display,
                "purchase_total_cents": result.purchase_total_cents,
                "valor_compra": str(result.valor_compra),
                "fidelidade_id": result.fidelidade_id,
                "code": result.code,
            },
            status=status.HTTP_201_CREATED,
        )