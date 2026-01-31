# djangoapp/fidelidade/api/views/me.py
from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.me import (
    FidelidadeMeStatsSerializer,
    FidelidadeMeSummarySerializer,
)
from djangoapp.fidelidade.ledger import (
    get_available_points,
    get_days_to_expiry,
    get_expiry_date,
    get_ledger_balance,
    get_today_credited_points,
)
from djangoapp.fidelidade.services.ledger_service import (
    get_user_default_fidelidade,
    get_user_fidelity_stats,
)


class FidelidadeMeSummaryApiView(APIView):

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

class FidelidadeMeStatsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        print("USER: ", user)

        fidelidade = get_user_default_fidelidade(user)

        # In future we can allow ?range_days=...
        try:
            range_days = int(request.query_params.get("range_days", "30"))
        except ValueError:
            range_days = 30

        if range_days <= 0 or range_days > 365:
            range_days = 30

        stats = get_user_fidelity_stats(
            user=user,
            fidelidade=fidelidade,
            range_days=range_days,
        )

        payload = {
            "range_days": stats.range_days,
            "since": stats.since,
            "until": stats.until,
            "points_earned": stats.points_earned,
            "points_spent": stats.points_spent,
            "visits": stats.visits,
            "last_visit": stats.last_visit,
        }

        serializer = FidelidadeMeStatsSerializer(payload)
        return Response(serializer.data)