# djangoapp/fidelidade/api/views/me.py
from __future__ import annotations

from dataclasses import asdict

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
    get_last_purchase_dt,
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

        ultima_visita = get_last_purchase_dt(user, fidelidade=fidelidade)

        payload = {
            "fidelidade_id": fidelidade.id if fidelidade else None,
            "fidelidade_nome": fidelidade.nome if fidelidade else None,
            "saldo_total": saldo_total,
            "pontos_disponiveis": disponiveis,
            "pontos_indisponiveis": indisponiveis,
            "dias_para_expirar": dias,
            "data_expiracao": data_exp,
            "ultima_visita": ultima_visita,
        }

        ser = FidelidadeMeSummarySerializer(payload)
        return Response(ser.data)


class FidelidadeMeStatsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        fidelidade = get_user_default_fidelidade(user)

        # Query param opcional ?range_days=...
        try:
            recent_days = int(request.query_params.get("range_days", "30"))
        except ValueError:
            recent_days = 30

        if recent_days <= 0 or recent_days > 365:
            recent_days = 30

        # Usa a API correta do service (recent_days, não range_days)
        stats = get_user_fidelity_stats(
            user=user,
            fidelidade=fidelidade,
            recent_days=recent_days,
        )

        # stats = {"recent": FidelityScopeStats, "all": FidelityScopeStats}
        payload = {
            "fidelidade_id": fidelidade.id if fidelidade else None,
            "fidelidade_nome": fidelidade.nome if fidelidade else None,
            "recent": asdict(stats["recent"]),
            "all": asdict(stats["all"]),
        }

        serializer = FidelidadeMeStatsSerializer(payload)
        return Response(serializer.data)