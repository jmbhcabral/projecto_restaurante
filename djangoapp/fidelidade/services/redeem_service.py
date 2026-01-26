# djangoapp/fidelidade/services/redeem_service.py
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from djangoapp.fidelidade.ledger import get_available_points
from djangoapp.fidelidade.models import Fidelidade, MovimentoPontos


class InsufficientPointsError(Exception):
    pass


@transaction.atomic
def redeem_points(*, utilizador, fidelidade_id: int, pontos: Decimal, code: str | None = None) -> MovimentoPontos:
    """Create a DEBITO_RES movement if user has enough available points."""
    fidelidade = Fidelidade.objects.get(pk=fidelidade_id)

    available = get_available_points(utilizador, fidelidade=fidelidade)

    # Ensure Decimal comparison (available may be int/Decimal depending on aggregates)
    available_dec = Decimal(str(available))

    if pontos > available_dec:
        raise InsufficientPointsError("Pontos insuficientes para resgatar.")

    movement = MovimentoPontos.objects.create(
        utilizador=utilizador,
        fidelidade=fidelidade,
        tipo="DEBITO_RES",
        status="CONFIRMADO",
        pontos=pontos,
        code=code,
        criado_em=timezone.now(),
    )

    return movement