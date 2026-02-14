# djangoapp/fidelidade/services/ledger_service.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import Max, Q, Sum
from django.utils import timezone

from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos


def get_user_default_fidelidade(utilizador):
    """Return the user's most recent loyalty program based on ledger."""
    last = (
        MovimentoPontos.objects.filter(utilizador=utilizador, status="CONFIRMADO")
        .order_by("-criado_em")
        .select_related("fidelidade")
        .first()
    )
    return last.fidelidade if last else None


def _decimal_points_to_milli(value: Decimal) -> int:
    # English comment: Convert Decimal points (3dp) -> milli int safely.
    d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


def _sum_points_milli(qs, *, filter_q: Q) -> int:
    """
    English comment:
    Sum points in milli-units, supporting both:
    - new field: pontos_milli (int)
    - legacy field: pontos (Decimal, 3dp), when pontos_milli is NULL
    """
    # New data (fast path)
    new_sum = (
        qs.filter(filter_q, pontos_milli__isnull=False)
        .aggregate(total=Sum("pontos_milli"))
        .get("total")
        or 0
    )

    # Legacy data (fallback)
    legacy_sum_dec = (
        qs.filter(filter_q, pontos_milli__isnull=True)
        .aggregate(total=Sum("pontos"))
        .get("total")
        or Decimal("0")
    )

    legacy_sum_milli = _decimal_points_to_milli(Decimal(legacy_sum_dec))

    return int(new_sum) + int(legacy_sum_milli)


@dataclass
class FidelityScopeStats:
    scope: str
    range_days: int | None
    since: object | None  # DateTime | None
    until: object         # DateTime
    visits: int
    rewards_count: int
    last_visit: object | None  # DateTime | None

    # milli-points (int)
    points_earned_milli: int
    points_spent_rewards_milli: int
    points_expired_milli: int


def _build_scope_stats(
    base_qs,
    *,
    scope: str,
    days: int | None,
) -> FidelityScopeStats:
    """
    Build aggregated stats for a given time scope (milli-points).

    - visits                     -> count of CREDITO + DEBITO_RES with source="STAFF"
    - rewards_count              -> count of DEBITO_RES (all sources)
    - last_visit                 -> latest CREDITO/DEBITO_RES with source="STAFF"
    - points_earned_milli        -> sum of CREDITO (pontos_milli + legacy pontos)
    - points_spent_rewards_milli -> sum of DEBITO_RES (pontos_milli + legacy pontos)
    - points_expired_milli       -> sum of DEBITO_EXP (pontos_milli + legacy pontos)
    """
    now = timezone.now()
    qs = base_qs

    if days is not None:
        since = now - timedelta(days=days)
        qs = qs.filter(criado_em__gte=since)
        range_days = days
    else:
        first_date = qs.order_by("criado_em").values_list("criado_em", flat=True).first()
        since = first_date
        range_days = None

    # Milli-aware sums with legacy fallback
    points_earned_milli = _sum_points_milli(qs, filter_q=Q(tipo="CREDITO"))
    points_spent_rewards_milli = _sum_points_milli(qs, filter_q=Q(tipo="DEBITO_RES"))
    points_expired_milli = _sum_points_milli(qs, filter_q=Q(tipo="DEBITO_EXP"))

    # last_visit: only staff actions
    last_visit = qs.aggregate(
        last_visit_dt=Max(
            "criado_em",
            filter=Q(
                tipo__in=["CREDITO", "DEBITO_RES"],
                source="STAFF",
            ),
        )
    )["last_visit_dt"]

    # Visits: credit + redeem, but only when done by staff (restaurant visit)
    visits = qs.filter(
        tipo__in=["CREDITO", "DEBITO_RES"],
        source="STAFF",
    ).count()

    # Rewards count: all redeems, regardless of source
    rewards_count = qs.filter(tipo="DEBITO_RES").count()

    return FidelityScopeStats(
        scope=scope,
        range_days=range_days,
        since=since,
        until=now,
        visits=visits,
        rewards_count=rewards_count,
        last_visit=last_visit,
        points_earned_milli=points_earned_milli,
        points_spent_rewards_milli=points_spent_rewards_milli,
        points_expired_milli=points_expired_milli,
    )


def get_user_fidelity_stats(
    user,
    *,
    fidelidade=None,
    recent_days: int = 30,
) -> dict:
    """
    Return stats for the user fidelity account, split into:
    - recent: last `recent_days` days
    - all: all-time

    Values are returned as milli-points (int), legacy-compatible.
    """
    qs = MovimentoPontos.objects.filter(utilizador=user, status="CONFIRMADO")

    if fidelidade is not None:
        qs = qs.filter(fidelidade=fidelidade)

    recent = _build_scope_stats(qs, scope="recent", days=recent_days)
    all_time = _build_scope_stats(qs, scope="all", days=None)

    return {
        "recent": recent,
        "all": all_time,
    }