# djangoapp/fidelidade/api/views/staff_user_lookup.py
from __future__ import annotations

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.staff_user_lookup import (
    StaffUserLookupResponseSerializer,
)
from djangoapp.fidelidade.ledger import (
    get_available_points_milli,
    get_ledger_balance_milli,
    get_today_credited_points_milli,
)
from djangoapp.fidelidade.services.entitlement_query_service import (
    get_effective_entitlement_for_user,
)
from djangoapp.fidelidade.services.user_lookup_service import (
    UserLookupNotFound,
    find_user_by_query,
)
from djangoapp.perfil.permissions import IsAcessoRestrito


def format_points_milli_pt(milli: int) -> str:
    # English comment: Format milli points as "X,YYY" (PT) without floats.
    sign = "-" if milli < 0 else ""
    abs_m = abs(int(milli))
    whole = abs_m // 1000
    frac = abs_m % 1000
    return f"{sign}{whole},{frac:03d}"


class FidelidadeStaffUserLookupApiView(APIView):
    """
    API para buscar um utilizador pelo número de cliente, email ou telemóvel

    GET /api/fidelidade/staff/user-lookup/?q=...

    Response devolve:
    - source of truth: *_milli (int)
    - UI helpers: *_display (string PT)
    - compat: saldo_total/pontos_* (string) -> igual ao display
    """
    permission_classes = [IsAcessoRestrito]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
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
                {
                    "error": {
                        "code": "NO_FIDELIDADE",
                        "message": f"Cliente {perfil.numero_cliente} não tem fidelidade atribuída.",
                    }
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        saldo_total_milli = get_ledger_balance_milli(hit.user, fidelidade=fidelidade)
        indisponiveis_milli = get_today_credited_points_milli(hit.user, fidelidade=fidelidade)
        disponiveis_milli = get_available_points_milli(hit.user, fidelidade=fidelidade)

        saldo_total_display = format_points_milli_pt(saldo_total_milli)
        disponiveis_display = format_points_milli_pt(disponiveis_milli)
        indisponiveis_display = format_points_milli_pt(indisponiveis_milli)

        nome = " ".join(
            [
                (getattr(hit.user, "first_name", "") or "").strip(),
                (getattr(hit.user, "last_name", "") or "").strip(),
            ]
        ).strip()

        effective_entitlement = get_effective_entitlement_for_user(user=hit.user)

        payload = {
            "user_id": hit.user.id,
            "nome": nome,
            "email": getattr(hit.user, "email", None),

            "numero_cliente": perfil.numero_cliente,
            "fidelidade": {"id": fidelidade.id, "nome": fidelidade.nome},

            # Source of truth
            "saldo_total_milli": saldo_total_milli,
            "pontos_disponiveis_milli": disponiveis_milli,
            "pontos_indisponiveis_milli": indisponiveis_milli,

            # UI helpers
            "saldo_total_display": saldo_total_display,
            "pontos_disponiveis_display": disponiveis_display,
            "pontos_indisponiveis_display": indisponiveis_display,

            # Backward compatibility (keep old keys)
            "saldo_total": saldo_total_display,
            "pontos_disponiveis": disponiveis_display,
            "pontos_indisponiveis": indisponiveis_display,

            # Loyalty
            "loyalty": {
      # English comment: Effective plan used for purchase calculations.
      "effective_plan": {
          "code": effective_entitlement.plan.code,
          "title": effective_entitlement.plan.title,
          "kind": effective_entitlement.plan.kind,
          "is_default": effective_entitlement.is_default,
      },

      # English comment: Raw entitlement status (if any), for staff validation UI.
      "entitlement": None if not effective_entitlement.entitlement else {
          "id": effective_entitlement.entitlement.pk,
          "status": effective_entitlement.entitlement.status,
          "valid_from": effective_entitlement.entitlement.valid_from,
          "valid_to": effective_entitlement.entitlement.valid_to,
          "proof_type": effective_entitlement.entitlement.proof_type,
          "proof_ref": effective_entitlement.entitlement.proof_ref,
          "approved_by": effective_entitlement.entitlement.approved_by_id,
          "is_valid_now": effective_entitlement.entitlement.is_valid_now(),
      },
  },
        }

        ser = StaffUserLookupResponseSerializer(payload)
        return Response({"ok": True, "result": ser.data})