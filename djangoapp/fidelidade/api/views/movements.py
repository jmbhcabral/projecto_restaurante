# djangoapp/fidelidade/api/views/movements.py
from __future__ import annotations

from datetime import datetime, time
from typing import Any, Iterable

from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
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

    # English (optional, future-proof)
    "CREDIT": "crédito",
    "REDEEM": "resgate",
    "EXPIRE": "expiração",
    "ADJUST": "ajuste",
}


def _to_aware_dt(value: Any) -> datetime | None:
    """
    Convert movement 'data' field to an aware datetime (best effort).
    Expects ISO datetime string or datetime instance.
    Returns None if can't parse.

    # NOTE: Comments in English per project conventions.
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip()
        if not s:
            return None
        dt = parse_datetime(s)
        if dt is None:
            # If backend ever returns date-only, treat as start of day (local timezone).
            d = parse_date(s)
            if d is None:
                return None
            dt = datetime.combine(d, time.min)

    if timezone.is_naive(dt):
        return timezone.make_aware(dt, timezone.get_current_timezone())

    return dt


def _filter_movements(
    movimentos: Iterable[dict[str, Any]],
    tipo: str | None,
    from_date: str | None,
    to_date: str | None,
) -> list[dict[str, Any]]:
    """
    Filters in-memory list of movement dicts by type and date range.

    - tipo: exact match, case-insensitive
    - from/to: inclusive date range (YYYY-MM-DD)

    # NOTE: Comments in English per project conventions.
    """
    tipo_norm = (tipo or "").strip().lower() or None

    d_from = parse_date(from_date) if from_date else None
    d_to = parse_date(to_date) if to_date else None

    # Normalize to aware datetimes (local tz) for inclusive comparisons.
    tz = timezone.get_current_timezone()

    dt_from = timezone.make_aware(datetime.combine(d_from, time.min), tz) if d_from else None
    dt_to = timezone.make_aware(datetime.combine(d_to, time.max), tz) if d_to else None

    out: list[dict[str, Any]] = []

    for m in movimentos:
        # tipo filter
        tipo_norm = (tipo or "").strip().lower()
        if tipo_norm:
            # Map enum/alias → human label
            tipo_mapped = TIPO_ALIASES.get(tipo_norm.upper(), tipo_norm)

            m_tipo = str(m.get("tipo", "")).strip().lower()
            if m_tipo != tipo_mapped:
                continue

        # date filters
        if dt_from or dt_to:
            dt = _to_aware_dt(m.get("data"))
            if dt is None:
                # If we can't parse date, we exclude it when a date filter is active.
                continue

            if dt_from and dt < dt_from:
                continue
            if dt_to and dt > dt_to:
                continue

        out.append(m)

    return out


class FidelidadeMeMovementsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        movimentos = get_movimentos_pontos(user)

        # Filters (real, in-memory) - applied BEFORE pagination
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