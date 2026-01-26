# djangoapp/fidelidade/api/views/me.py
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.me import FidelidadeMeSummarySerializer
from djangoapp.fidelidade.ledger import (
    get_available_points,
    get_days_to_expiry,
    get_expiry_date,
    get_ledger_balance,
    get_today_credited_points,
)
from djangoapp.fidelidade.services.ledger_service import get_user_default_fidelidade


class FidelidadeMeSummaryApiView(APIView):
    print("FidelidadeMeSummaryApiView")
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        fidelidade = get_user_default_fidelidade(user)

        saldo_total = get_ledger_balance(user, fidelidade=fidelidade)
        indisponiveis = get_today_credited_points(user, fidelidade=fidelidade)
        disponiveis = get_available_points(user, fidelidade=fidelidade)

        dias = get_days_to_expiry(user, dias_inatividade=45, fidelidade=fidelidade)
        data_exp = get_expiry_date(user, dias_inatividade=45, fidelidade=fidelidade)

        payload = {
            "fidelidade_id": fidelidade.id if fidelidade else None,
            "fidelidade_nome": fidelidade.nome if fidelidade else None,
            "saldo_total": saldo_total,
            "pontos_disponiveis": disponiveis,
            "pontos_indisponiveis": indisponiveis,
            "dias_para_expirar": dias,
            "data_expiracao": data_exp,
        }

        ser = FidelidadeMeSummarySerializer(payload)
        return Response(ser.data)