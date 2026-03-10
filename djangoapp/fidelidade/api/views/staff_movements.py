# djangoapp/fidelidade/api/views/staff_movements.py
from __future__ import annotations

from datetime import datetime, time
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.movements import MovimentoPontosItemSerializer
from djangoapp.fidelidade.api.serializers.staff_movements import (
    StaffMovementsQuerySerializer,
)
from djangoapp.fidelidade.api.utils import resolve_target_user
from djangoapp.fidelidade.models.fidelidade_audit_read import FidelidadeAuditRead
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.fidelidade.services.user_lookup_service import UserLookupNotFound
from djangoapp.perfil.permissions import IsAcessoRestrito
from djangoapp.utils.request_meta import get_client_ip, get_user_agent


def _decimal_points_to_milli(value: Decimal) -> int:
    # English comment: Convert Decimal points (3dp) -> milli int safely.
    d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


def _milli_to_decimal_points(value_milli: int) -> Decimal:
    # English comment: Convert milli int -> Decimal points (3dp).
    return (Decimal(value_milli) / Decimal("1000")).quantize(Decimal("0.001"))


def _format_milli_points_pt(milli: int) -> str:
    # English comment: Format milli points as "X,YYY" (PT) without floats.
    sign = "-" if milli < 0 else ""
    abs_m = abs(int(milli))
    whole = abs_m // 1000
    frac = abs_m % 1000
    return f"{sign}{whole},{frac:03d}"


def _get_points_milli(m: MovimentoPontos) -> int:
    """
    English comment:
    Unified read:
    - new: pontos_milli (int)
    - legacy: pontos (Decimal, 3dp)
    """
    if getattr(m, "pontos_milli", None) is not None:
        return int(m.pontos_milli)
    return _decimal_points_to_milli(Decimal(m.pontos or 0))


class FidelidadeStaffMovementsApiView(APIView):
    """API para listar movimentos de pontos de um utilizador (staff)."""

    permission_classes = [IsAcessoRestrito]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "staff_movements"

    def get(self, request):
        qser = StaffMovementsQuerySerializer(data=request.query_params)
        qser.is_valid(raise_exception=True)
        params = qser.validated_data

        q = params.get("q")
        user_id = params.get("user_id")

        try:
            target_user = resolve_target_user(q=q, user_id=user_id)
        except UserLookupNotFound:
            target_user = None

        if not target_user:
            return Response(
                {"error": {"code": "USER_NOT_FOUND", "message": "User not found"}},
                status=status.HTTP_404_NOT_FOUND,
            )

        FidelidadeAuditRead.objects.create(
            actor=request.user,
            target_user=target_user,
            action=FidelidadeAuditRead.Action.STAFF_MOVEMENTS_VIEW,
            ip=get_client_ip(request),
            user_agent=get_user_agent(request),
            query={
                "q": q,
                "user_id": user_id,
                "fidelidade_id": params.get("fidelidade_id"),
                "source": params.get("source"),
                "tipo": params.get("tipo"),
                "date_from": str(params.get("date_from")) if params.get("date_from") else None,
                "date_to": str(params.get("date_to")) if params.get("date_to") else None,
                "min_pontos_milli": params.get("min_pontos_milli"),
                "max_pontos_milli": params.get("max_pontos_milli"),
                "min_pontos": str(params.get("min_pontos")) if params.get("min_pontos") is not None else None,
                "max_pontos": str(params.get("max_pontos")) if params.get("max_pontos") is not None else None,
                "page": params["page"],
                "page_size": params["page_size"],
            },
        )

        qs = (
            MovimentoPontos.objects.filter(
                utilizador=target_user,
                status=MovimentoPontos.Status.CONFIRMADO,
            )
            .select_related("executed_by")
            .order_by("-criado_em")
        )

        fidelidade_id = params.get("fidelidade_id")
        if fidelidade_id:
            qs = qs.filter(fidelidade_id=fidelidade_id)

        source = params.get("source")
        if source:
            qs = qs.filter(source=source)

        tipo = params.get("tipo")
        if tipo:
            qs = qs.filter(tipo=tipo)

        tz = timezone.get_current_timezone()

        date_from = params.get("date_from")
        if date_from:
            dt_from = timezone.make_aware(datetime.combine(date_from, time.min), tz)
            qs = qs.filter(criado_em__gte=dt_from)

        date_to = params.get("date_to")
        if date_to:
            dt_to = timezone.make_aware(datetime.combine(date_to, time.max), tz)
            qs = qs.filter(criado_em__lte=dt_to)

        # --- Points filters (milli as source of truth; legacy fallback) ---
        min_milli = params.get("min_pontos_milli")
        if min_milli is not None:
            min_dec = _milli_to_decimal_points(int(min_milli))
            qs = qs.filter(
                Q(pontos_milli__gte=min_milli)
                | Q(pontos_milli__isnull=True, pontos__gte=min_dec)
            )

        max_milli = params.get("max_pontos_milli")
        if max_milli is not None:
            max_dec = _milli_to_decimal_points(int(max_milli))
            qs = qs.filter(
                Q(pontos_milli__lte=max_milli)
                | Q(pontos_milli__isnull=True, pontos__lte=max_dec)
            )

        total = qs.count()

        page = params["page"]
        page_size = params["page_size"]
        start = (page - 1) * page_size
        end = start + page_size

        items_qs = qs[start:end]

        today = timezone.localdate()
        results = []

        for movimento in items_qs:
            criado_em_local = timezone.localtime(movimento.criado_em)

            disponivel_amanha = (
                movimento.tipo == MovimentoPontos.Tipo.CREDITO
                and criado_em_local.date() == today
            )
            expirado = movimento.tipo == MovimentoPontos.Tipo.DEBITO_EXP

            milli_unsigned = _get_points_milli(movimento)
            sign = -1 if movimento.tipo in (MovimentoPontos.Tipo.DEBITO_EXP, MovimentoPontos.Tipo.DEBITO_RES) else 1
            pontos_milli_signed = int(milli_unsigned) * sign
            pontos_display = _format_milli_points_pt(pontos_milli_signed)

            executed_by_label = None
            if movimento.executed_by_id:
                u = movimento.executed_by
                executed_by_label = (
                    u.get_full_name()
                    or getattr(u, "username", None)
                    or getattr(u, "email", None)
                )

            results.append(
                {
                    # ✅ FIX: devolver ISO datetime com hora e offset
                    "data": criado_em_local.isoformat(),

                    "tipo": movimento.get_tipo_display(),
                    "pontos_milli": pontos_milli_signed,
                    "pontos": pontos_display,
                    "cor": "orange"
                    if disponivel_amanha
                    else "red"
                    if expirado
                    else "green"
                    if movimento.tipo == MovimentoPontos.Tipo.CREDITO
                    else "blue",
                    "disponivel_amanha": disponivel_amanha,
                    "expirado": expirado,
                    "source": movimento.source or "SYSTEM",
                    "executed_by": executed_by_label,
                    "executed_by_id": movimento.executed_by_id,
                    "is_legacy": movimento.is_legacy,
                    "code": movimento.code,
                    "movement_id": movimento.id,
                    "fidelidade_id": movimento.fidelidade_id,

                    # Purchase snapshot
                    "purchase_total_cents": movimento.purchase_total_cents,

                    # ✅ opcional: manter EUR por defeito (igual a me/movements)
                    "purchase_currency": movimento.purchase_currency or "EUR",
                }
            )

        ser = MovimentoPontosItemSerializer(results, many=True)

        return Response(
            {
                "ok": True,
                "user_id": target_user.id,
                "count": total,
                "page": page,
                "page_size": page_size,
                "results": ser.data,
            }
        )