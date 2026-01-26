# djangoapp/fidelidade/api/views/staff_user_lookup.py
from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_user_lookup import (
    StaffUserLookupResponseSerializer,
)
from djangoapp.fidelidade.ledger import (
    get_available_points,
    get_ledger_balance,
    get_today_credited_points,
)
from djangoapp.fidelidade.services.user_lookup_service import (
    UserLookupNotFound,
    find_user_by_query,
)
from djangoapp.perfil.permissions import IsAcessoRestrito


class FidelidadeStaffUserLookupApiView(APIView):
    """
    API para buscar um utilizador pelo número de cliente, email ou telemóvel
  
    Request:
    GET /api/fidelidade/staff/user-lookup/?q=1234567890


    Response:
    {
        "ok": True,
        "result": {
            "user_id": 1,
            "nome": "John Doe",
            "email": "john.doe@example.com",
            "numero_cliente": "1234567890",
            "fidelidade": {"id": 1, "nome": "Fidelidade 1"},
            "saldo_total": 100,
            "pontos_disponiveis": 100,
            "pontos_indisponiveis": 0
        }
    }
    """
    permission_classes = [IsAcessoRestrito]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        print(q)
        if not q:
            return Response(
                {"error": {"code": "BAD_REQUEST", "message": "Parâmetro 'q' é obrigatório."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            hit = find_user_by_query(q)
        except UserLookupNotFound as e:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": str(e)}},
                status=status.HTTP_404_NOT_FOUND,
            )

        perfil = hit.perfil
        fidelidade = perfil.tipo_fidelidade

        if fidelidade is None:
            return Response(
                {"error": {"code": "NO_FIDELIDADE", "message": f"Cliente {perfil.numero_cliente} não tem fidelidade atribuída."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        saldo_total = get_ledger_balance(hit.user, fidelidade=fidelidade)
        indisponiveis = get_today_credited_points(hit.user, fidelidade=fidelidade)
        disponiveis = get_available_points(hit.user, fidelidade=fidelidade)

        payload = {
            "user_id": hit.user.id,
            "nome": f"{getattr(hit.user, 'first_name', '')} {getattr(hit.user, 'last_name', '')}".strip(),
            "email": getattr(hit.user, "email", None),
            "numero_cliente": perfil.numero_cliente,
            "fidelidade": {"id": fidelidade.id, "nome": fidelidade.nome},
            "saldo_total": str(saldo_total),
            "pontos_disponiveis": str(disponiveis),
            "pontos_indisponiveis": str(indisponiveis),
        }

        ser = StaffUserLookupResponseSerializer(payload)
        return Response({"ok": True, "result": ser.data})