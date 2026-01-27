# djangoapp/fidelidade/api/views/staff_movements.py
from __future__ import annotations

from datetime import datetime, time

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
from djangoapp.fidelidade.models import FidelidadeAuditRead, MovimentoPontos
from djangoapp.fidelidade.services.user_lookup_service import UserLookupNotFound
from djangoapp.perfil.permissions import IsAcessoRestrito
from djangoapp.utils.request_meta import get_client_ip, get_user_agent


class FidelidadeStaffMovementsApiView(APIView):
    """
    API para listar movimentos de pontos de um utilizador
    
    """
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

        # Audit read (who viewed whom)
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
                "min_pontos": str(params.get("min_pontos")) if params.get("min_pontos") is not None else None,
                "max_pontos": str(params.get("max_pontos")) if params.get("max_pontos") is not None else None,
                "page": params["page"],
                "page_size": params["page_size"],
            },
        )

        qs = MovimentoPontos.objects.filter(
            utilizador=target_user,
            status=MovimentoPontos.Status.CONFIRMADO,
        ).select_related("executed_by").order_by("-criado_em")

        fidelidade_id = params.get("fidelidade_id")
        if fidelidade_id:
            qs = qs.filter(fidelidade_id=fidelidade_id)

        source = params.get("source")
        if source:
            qs = qs.filter(source=source)

        tipo = params.get("tipo")
        if tipo:
            qs = qs.filter(tipo=tipo)

        date_from = params.get("date_from")
        if date_from:
            qs = qs.filter(criado_em__gte=datetime.combine(date_from, time.min))

        date_to = params.get("date_to")
        if date_to:
            qs = qs.filter(criado_em__lte=datetime.combine(date_to, time.max))

        min_pontos = params.get("min_pontos")
        if min_pontos is not None:
            qs = qs.filter(pontos__gte=min_pontos)

        max_pontos = params.get("max_pontos")
        if max_pontos is not None:
            qs = qs.filter(pontos__lte=max_pontos)

        total = qs.count()

        page = params["page"]
        page_size = params["page_size"]
        start = (page - 1) * page_size
        end = start + page_size

        items_qs = qs[start:end]

        # Build the same payload shape as ledger.get_movimentos_pontos (UI-friendly)
        today = timezone.localdate()
        results = []

        for movimento in items_qs:
            criado_em_local = timezone.localtime(movimento.criado_em)
            disponivel_amanha = (
                movimento.tipo == MovimentoPontos.Tipo.CREDITO
                and criado_em_local.date() == today
            )
            expirado = movimento.tipo == MovimentoPontos.Tipo.DEBITO_EXP

            pontos_float = float(movimento.pontos)
            if movimento.tipo in (MovimentoPontos.Tipo.DEBITO_EXP, MovimentoPontos.Tipo.DEBITO_RES):
                pontos_valor = f"-{pontos_float}"
            else:
                pontos_valor = pontos_float

            executed_by_label = None
            if movimento.executed_by_id:
                u = movimento.executed_by
                executed_by_label = (u.get_full_name() or getattr(u, "username", None) or getattr(u, "email", None))

            results.append(
                {
                    "data": criado_em_local.strftime("%Y-%m-%d"),
                    "tipo": movimento.get_tipo_display(),
                    "pontos": str(pontos_valor),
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