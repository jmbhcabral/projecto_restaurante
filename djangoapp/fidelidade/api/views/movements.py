# djangoapp/fidelidade/api/views/movements.py
from __future__ import annotations

from datetime import date
from typing import Any, Iterable

from django.utils.dateparse import parse_date
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.api.serializers.movements import MovimentoPontosItemSerializer
from djangoapp.fidelidade.ledger import get_movimentos_pontos

TIPO_ALIASES = {
    # Enum values
    "CREDITO": "crédito",
    "DEBITO_RES": "resgate",
    "DEBITO_EXP": "expiração",
    "AJUSTE": "ajuste",
    # English (optional)
    "CREDIT": "crédito",
    "REDEEM": "resgate",
    "EXPIRE": "expiração",
    "ADJUST": "ajuste",
}


def _extract_date(value: Any) -> date | None:
    """
    English comment:
    Best-effort to extract a date from a movement "data" field.
    Accepts ISO datetime, ISO date, or anything castable to string.
    """
    if value is None:
        return None

    s = str(value).strip()
    if not s:
        return None

    # If it's ISO datetime, first 10 chars are YYYY-MM-DD
    d = parse_date(s[:10])
    return d


def _normalize_movements_for_api(movimentos: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    English comment:
    Ensure payload matches MovimentoPontosItemSerializer:
    - data -> YYYY-MM-DD (date-only)
    - keep pontos_milli + pontos display as-is
    """
    out: list[dict[str, Any]] = []
    for m in movimentos:
        d = _extract_date(m.get("data"))
        if not d:
            # If missing/invalid, keep as-is; serializer will reject only if in page.
            # You can also choose to skip:
            # continue
            m2 = dict(m)
        else:
            m2 = dict(m)
            m2["data"] = d.isoformat()
        out.append(m2)
    return out


def _filter_movements(
    movimentos: Iterable[dict[str, Any]],
    tipo: str | None,
    from_date: str | None,
    to_date: str | None,
) -> list[dict[str, Any]]:
    """
    Filters in-memory list of movement dicts by type and date range.

    - tipo: exact match, case-insensitive (supports aliases)
    - from/to: inclusive date range (YYYY-MM-DD)

    English comments per project conventions.
    """
    tipo_norm = (tipo or "").strip().lower() or None

    d_from = parse_date(from_date) if from_date else None
    d_to = parse_date(to_date) if to_date else None

    tipo_mapped = None
    if tipo_norm:
        tipo_mapped = TIPO_ALIASES.get(tipo_norm.upper(), tipo_norm)

    out: list[dict[str, Any]] = []

    for m in movimentos:
        # tipo filter
        if tipo_mapped:
            m_tipo = str(m.get("tipo", "")).strip().lower()
            if m_tipo != tipo_mapped:
                continue

        # date filters
        if d_from or d_to:
            md = _extract_date(m.get("data"))
            if md is None:
                continue

            if d_from and md < d_from:
                continue
            if d_to and md > d_to:
                continue

        out.append(m)

    return out


class FidelidadeMeMovementsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        movimentos_raw = get_movimentos_pontos(user)

        # Normalize data format to YYYY-MM-DD for serializer (DateField)
        movimentos = _normalize_movements_for_api(movimentos_raw)

        # Filters (in-memory) - applied BEFORE pagination
        tipo = request.query_params.get("tipo")
        from_date = request.query_params.get("from")
        to_date = request.query_params.get("to")

        movimentos_filtrados = _filter_movements(
            movimentos=movimentos,
            tipo=tipo,
            from_date=from_date,
            to_date=to_date,
        )

        # Pagination (in-memory)
        page = int(request.query_params.get("page", "1"))
        page_size = int(request.query_params.get("page_size", "25"))
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)

        start = (page - 1) * page_size
        end = start + page_size
        items = movimentos_filtrados[start:end]

        ser = MovimentoPontosItemSerializer(items, many=True)

        return Response(
            {
                "count": len(movimentos_filtrados),
                "page": page,
                "page_size": page_size,
                "results": ser.data,
            }
        )