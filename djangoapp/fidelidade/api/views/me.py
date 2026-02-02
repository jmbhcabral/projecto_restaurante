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
    get_available_points_milli,
    get_days_to_expiry,
    get_expiry_date,
    get_last_purchase_dt,
    get_ledger_balance_milli,
    get_today_credited_points_milli,
)
from djangoapp.fidelidade.services.ledger_service import (
    get_user_default_fidelidade,
    get_user_fidelity_stats,
)


def _format_milli_points_pt(milli: int) -> str:
    """
    English comment:
    Format milli-points as a PT string using comma as decimal separator.
    Example: 1990 -> "1,990"; -500 -> "-0,500"
    """
    sign = "-" if milli < 0 else ""
    abs_m = abs(int(milli))
    whole = abs_m // 1000
    frac = abs_m % 1000
    return f"{sign}{whole},{frac:03d}"


class FidelidadeMeSummaryApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        fidelidade = get_user_default_fidelidade(user)

        # If user has no fidelity yet, keep a stable payload (zeros + nulls)
        if not fidelidade:
            payload = {
                "fidelidade_id": None,
                "fidelidade_nome": None,
                "saldo_total_milli": 0,
                "pontos_disponiveis_milli": 0,
                "pontos_indisponiveis_milli": 0,
                # UI helpers
                "saldo_total": _format_milli_points_pt(0),
                "pontos_disponiveis": _format_milli_points_pt(0),
                "pontos_indisponiveis": _format_milli_points_pt(0),
                "dias_para_expirar": None,
                "data_expiracao": None,
                "ultima_visita": None,
            }
            ser = FidelidadeMeSummarySerializer(payload)
            return Response(ser.data)

        saldo_total_milli = get_ledger_balance_milli(user, fidelidade=fidelidade)
        indisponiveis_milli = get_today_credited_points_milli(user, fidelidade=fidelidade)
        disponiveis_milli = get_available_points_milli(user, fidelidade=fidelidade)

        dias = get_days_to_expiry(user, dias_inatividade=45, fidelidade=fidelidade)
        data_exp = get_expiry_date(user, dias_inatividade=45, fidelidade=fidelidade)
        ultima_visita = get_last_purchase_dt(user, fidelidade=fidelidade)

        payload = {
            "fidelidade_id": fidelidade.id,
            "fidelidade_nome": fidelidade.nome,

            # Source of truth
            "saldo_total_milli": int(saldo_total_milli),
            "pontos_disponiveis_milli": int(disponiveis_milli),
            "pontos_indisponiveis_milli": int(indisponiveis_milli),

            # UI helpers (PT)
            "saldo_total": _format_milli_points_pt(int(saldo_total_milli)),
            "pontos_disponiveis": _format_milli_points_pt(int(disponiveis_milli)),
            "pontos_indisponiveis": _format_milli_points_pt(int(indisponiveis_milli)),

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

        # Optional: ?range_days=...
        try:
            recent_days = int(request.query_params.get("range_days", "30"))
        except ValueError:
            recent_days = 30

        if recent_days <= 0 or recent_days > 365:
            recent_days = 30

        stats = get_user_fidelity_stats(
            user=user,
            fidelidade=fidelidade,
            recent_days=recent_days,
        )

        recent_dict = asdict(stats["recent"])
        all_dict = asdict(stats["all"])

        # Add UI helper strings (PT) expected by the recommended serializer.
        # NOTE: Values are milli-points (int) already.
        recent_dict["points_earned"] = _format_milli_points_pt(recent_dict["points_earned_milli"])
        recent_dict["points_spent_rewards"] = _format_milli_points_pt(recent_dict["points_spent_rewards_milli"])
        recent_dict["points_expired"] = _format_milli_points_pt(recent_dict["points_expired_milli"])

        all_dict["points_earned"] = _format_milli_points_pt(all_dict["points_earned_milli"])
        all_dict["points_spent_rewards"] = _format_milli_points_pt(all_dict["points_spent_rewards_milli"])
        all_dict["points_expired"] = _format_milli_points_pt(all_dict["points_expired_milli"])

        payload = {
            "fidelidade_id": fidelidade.id if fidelidade else None,
            "fidelidade_nome": fidelidade.nome if fidelidade else None,
            "recent": recent_dict,
            "all": all_dict,
        }

        serializer = FidelidadeMeStatsSerializer(payload)
        return Response(serializer.data)