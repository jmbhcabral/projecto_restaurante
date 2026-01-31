# djangoapp/fidelidade/services/ledger_service.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.db.models import Max, Q, Sum
from django.utils import timezone

from djangoapp.fidelidade.models import MovimentoPontos


def get_user_default_fidelidade(utilizador):
    """Return the user's most recent loyalty program based on ledger."""
    last = (
        MovimentoPontos.objects
        .filter(utilizador=utilizador, status="CONFIRMADO")
        .order_by("-criado_em")
        .select_related("fidelidade")
        .first()
    )
    return last.fidelidade if last else None


@dataclass
class FidelityScopeStats:
    scope: str
    range_days: int | None
    since: object | None  # DateTime | None
    until: object         # DateTime
    visits: int
    rewards_count: int
    last_visit: object | None  # DateTime | None
    points_earned: Decimal
    points_spent_rewards: Decimal
    points_expired: Decimal


def _build_scope_stats(
    base_qs,
    *,
    scope: str,
    days: int | None,
) -> FidelityScopeStats:
    """
    Build aggregated stats for a given time scope.

    - visits               -> count of CREDITO + DEBITO_RES with source="STAFF"
    - rewards_count        -> count of DEBITO_RES (all sources)
    - last_visit           -> latest CREDITO/DEBITO_RES with source="STAFF"
    - points_earned        -> sum of CREDITO pontos
    - points_spent_rewards -> sum of DEBITO_RES pontos
    - points_expired       -> sum of DEBITO_EXP pontos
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

    agg = qs.aggregate(
        earned_raw=Sum("pontos", filter=Q(tipo="CREDITO")),
        spent_rewards_raw=Sum("pontos", filter=Q(tipo="DEBITO_RES")),
        expired_raw=Sum("pontos", filter=Q(tipo="DEBITO_EXP")),
        last_visit_dt=Max(
            "criado_em",
            filter=Q(
                tipo__in=["CREDITO", "DEBITO_RES"],
                source="STAFF",
            ),
        ),
    )

    points_earned = agg["earned_raw"] or Decimal("0")
    points_spent_rewards = agg["spent_rewards_raw"] or Decimal("0")
    points_expired = agg["expired_raw"] or Decimal("0")
    last_visit = agg["last_visit_dt"]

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
        points_earned=points_earned,
        points_spent_rewards=points_spent_rewards,
        points_expired=points_expired,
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
    """

    # Keep field name consistent with get_user_default_fidelidade
    qs = MovimentoPontos.objects.filter(utilizador=user, status="CONFIRMADO")

    if fidelidade is not None:
        qs = qs.filter(fidelidade=fidelidade)

    recent = _build_scope_stats(qs, scope="recent", days=recent_days)
    all_time = _build_scope_stats(qs, scope="all", days=None)

    return {
        "recent": recent,
        "all": all_time,
    }