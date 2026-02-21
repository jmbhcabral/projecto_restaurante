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
    # English (optional)
    "CREDIT": "crédito",
    "REDEEM": "resgate",
    "EXPIRE": "expiração",
    "ADJUST": "ajuste",
}

def _derive_origin_from_code(code: str | None) -> dict[str, Any]:
    """
    Best-effort derivation of an origin descriptor from a movement code.
    This is intentionally simple for now (DB/admin mapping comes later).
    """
    c = (code or "").strip()
    if not c:
        return {}

    # Purchases (QR, manual, etc.)
    if c.startswith("PURCHASE:"):
        return {"origin_key": "purchase"}

    # Profile bonus
    if c == "PROFILE_COMPLETED_BONUS":
        return {"origin_key": "profile_completed"}

    # Level up
    if c.startswith("LEVEL_UP:"):
        # Example: LEVEL_UP:L1
        parts = c.split(":", 1)
        ref = parts[1] if len(parts) > 1 else None
        return {"origin_key": "level_up", "origin_ref": ref}

    # Achievements / missions
    if c.startswith("ACH:"):
        # Example: ACH:weekly_2_distinct_days:2026-W08
        parts = c.split(":")
        # parts[0] = "ACH"
        ach_key = parts[1] if len(parts) > 1 else None
        window = parts[2] if len(parts) > 2 else None

        meta: dict[str, Any] = {}
        if window:
            meta["window"] = window

        out: dict[str, Any] = {"origin_key": "achievement"}
        if ach_key:
            out["origin_ref"] = ach_key
        if meta:
            out["origin_meta"] = meta
        return out

    return {"origin_key": "unknown"}


def _parse_points_milli_from_display(pontos: Any) -> int | None:
    """
    Convert legacy display string to milli-points (best effort).
    Accepts "0.30", "0,30", "-1.00", "1,000" style values.
    Returns None if it can't parse safely.
    """
    if pontos is None:
        return None

    s = str(pontos).strip()
    if not s:
        return None

    # Normalize: remove spaces, use dot as decimal separator
    s = s.replace(" ", "").replace(",", ".")
    # If it has more than one dot (e.g. thousands separators), bail out
    if s.count(".") > 1:
        return None

    try:
        # We only need milli precision; float is acceptable here for legacy fallback,
        # but we keep it best-effort (backend source of truth should be pontos_milli).
        val = float(s)
    except ValueError:
        return None

    # Convert to milli (3dp)
    return int(round(val * 1000))


def _to_aware_dt(value: Any) -> datetime | None:
    """
    English comment:
    Convert movement 'data' field to an aware datetime (best effort).
    Expects ISO datetime string or datetime instance.
    Falls back to date-only -> start of day.
    Returns None if it can't parse.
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
            # If backend returns date-only, treat as start of day (local timezone).
            d = parse_date(s[:10])
            if d is None:
                return None
            dt = datetime.combine(d, time.min)

    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt, timezone.get_current_timezone())

    return dt


def _filter_movements(
    movimentos: Iterable[dict[str, Any]],
    tipo: str | None,
    from_date: str | None,
    to_date: str | None,
) -> list[dict[str, Any]]:
    """
    Filters in-memory list of movement dicts by type and date range.

    - tipo: exact match, case-insensitive (supports aliases)
    - from/to: inclusive date range (YYYY-MM-DD) evaluated in local timezone.

    English comments per project conventions.
    """
    tipo_norm = (tipo or "").strip().lower() or None
    tipo_mapped = TIPO_ALIASES.get(tipo_norm.upper(), tipo_norm) if tipo_norm else None

    d_from = parse_date(from_date) if from_date else None
    d_to = parse_date(to_date) if to_date else None

    out: list[dict[str, Any]] = []

    for m in movimentos:
        # tipo filter
        if tipo_mapped:
            m_tipo = str(m.get("tipo", "")).strip().lower()
            if m_tipo != tipo_mapped:
                continue

        # date filters (by day, but using datetime-aware parsing)
        if d_from or d_to:
            dt = _to_aware_dt(m.get("data"))
            if dt is None:
                continue

            md = timezone.localtime(dt).date()
            if d_from and md < d_from:
                continue
            if d_to and md > d_to:
                continue

        out.append(m)

    return out


def _safe_int(value: str | None, default: int) -> int:
    try:
        return int(value or str(default))
    except (TypeError, ValueError):
        return default


class FidelidadeMeMovementsApiView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        # IMPORTANT:
        # Keep `data` as datetime (ISO) and rely on serializer DateTimeField.
        # If ledger returns datetime objects, DRF will handle it.
        # If it returns ISO strings, DRF will parse them.
        movimentos = get_movimentos_pontos(user)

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
        page = max(_safe_int(request.query_params.get("page"), 1), 1)
        page_size = _safe_int(request.query_params.get("page_size"), 25)
        page_size = min(max(page_size, 1), 100)

        start = (page - 1) * page_size
        end = start + page_size
        raw_items = movimentos_filtrados[start:end]

        # Enrich items with origin_* and ensure pontos_milli is present (best effort).
        items: list[dict[str, Any]] = []
        for m in raw_items:
            mm = dict(m)

            # Ensure pontos_milli exists (do not override if already present).
            if mm.get("pontos_milli") is None:
                fallback = _parse_points_milli_from_display(mm.get("pontos"))
                if fallback is not None:
                    mm["pontos_milli"] = fallback

            # Derive origin info from `code`.
            origin = _derive_origin_from_code(mm.get("code"))
            mm.update(origin)

            items.append(mm)

        ser = MovimentoPontosItemSerializer(items, many=True)

        return Response(
            {
                "count": len(movimentos_filtrados),
                "page": page,
                "page_size": page_size,
                "results": ser.data,
            }
        )