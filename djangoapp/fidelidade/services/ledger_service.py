# djangoapp/fidelidade/services/ledger_service.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.db.models import Case, Count, DecimalField, F, Q, Sum, When
from django.utils import timezone

from djangoapp.fidelidade.models import Fidelidade, MovimentoPontos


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
class UserFidelityStats:
    range_days: int
    since: timezone.datetime
    until: timezone.datetime
    points_earned: Decimal
    points_spent: Decimal
    visits: int
    last_visit: timezone.datetime | None

def get_user_fidelity_stats(
    user,
    fidelidade: Fidelidade | None,
    range_days: int = 30,
) -> UserFidelityStats:
    """
    Compute simple stats for the given user and fidelity program
    over the last `range_days` days.

    Assumes:
    - CREDITO: `pontos` is positive
    - DEBITO_RES / DEBITO_EXP: `pontos` is also positive
    """

    if not fidelidade:
        # No fidelity record, everything is zeroed
        now = timezone.now()
        return UserFidelityStats(
            range_days=range_days,
            since=now - timedelta(days=range_days),
            until=now,
            points_earned=Decimal("0"),
            points_spent=Decimal("0"),
            visits=0,
            last_visit=None,
        )

    now = timezone.now()
    since = now - timedelta(days=range_days)

    qs = MovimentoPontos.objects.filter(
        utilizador=user,
        fidelidade=fidelidade,
        criado_em__gte= since,
    )

    agg = qs.aggregate(
        earned_raw=Sum(
            Case(
                When(tipo="CREDITO", then=F("pontos")),
                default=0,
                output_field=DecimalField(max_digits=12,decimal_places=2),
            )
        ),
        spent_raw=Sum(
            Case(
                When(tipo__in=["DEBITO_RES", "DEBITO_EXP"], then=F("pontos")),
                default=0,
                output_field=DecimalField(max_digits=12, decimal_places=2),
            )
        ),
        visits=Count(
            "id",
            filter=Q(tipo="CREDITO", source="STAFF") | Q(tipo="DEBITO_RES", source="STAFF"),
            distinct=True,
        ),
    )

    points_earned = agg["earned_raw"] or Decimal("0")
    points_spent = agg["spent_raw"] or Decimal("0")



    # last visit with associated buy
    last_visit = (
        qs.filter(tipo="CREDITO", source="STAFF")
        .order_by("-criado_em")
        .values_list("criado_em", flat=True)
        .first()
    )
    print("Last Visit: ", last_visit)

    return UserFidelityStats(
        range_days=range_days,
        since=since,
        until=now,
        points_earned=points_earned,
        points_spent=points_spent,
        visits=agg["visits"] or 0,
        last_visit=last_visit,
    )
