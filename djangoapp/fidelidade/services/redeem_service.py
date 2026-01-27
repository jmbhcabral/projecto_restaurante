# djangoapp/fidelidade/services/redeem_service.py
from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from djangoapp.fidelidade.ledger import get_available_points
from djangoapp.fidelidade.models import Fidelidade, MovimentoPontos

User = get_user_model()


class InsufficientPointsError(Exception):
    pass


@transaction.atomic
def redeem_points_staff(
    *,
    utilizador,
    executed_by: User,  # NEW
    fidelidade_id: int,
    pontos: Decimal,
    code: str | None = None,
) -> MovimentoPontos:
    """Create a DEBITO_RES movement executed by staff."""
    fidelidade = Fidelidade.objects.get(pk=fidelidade_id)
    pontos = Decimal(str(pontos)).quantize(Decimal("0.001"))

    available = get_available_points(utilizador, fidelidade=fidelidade)
    available_dec = Decimal(str(available)).quantize(Decimal("0.001"))

    if pontos > available_dec:
        raise InsufficientPointsError("Pontos insuficientes para resgatar.")

    if not code:
        code = f"REDEEM:STAFF:{uuid4().hex}"

    movement = MovimentoPontos.objects.create(
        utilizador=utilizador,
        fidelidade=fidelidade,
        tipo=MovimentoPontos.Tipo.DEBITO_RES,
        status=MovimentoPontos.Status.CONFIRMADO,
        pontos=pontos,
        code=code,
        source=MovimentoPontos.Source.STAFF,
        executed_by=executed_by,
        criado_em=timezone.now(),
    )

    return movement


@transaction.atomic
def redeem_points_system(
    *,
    utilizador,
    fidelidade_id: int,
    pontos: Decimal,
    code: str | None = None,
) -> MovimentoPontos:
    """System-initiated debit (rare)."""
    fidelidade = Fidelidade.objects.get(pk=fidelidade_id)
    pontos = Decimal(str(pontos)).quantize(Decimal("0.001"))

    available = get_available_points(utilizador, fidelidade=fidelidade)
    available_dec = Decimal(str(available)).quantize(Decimal("0.001"))

    if pontos > available_dec:
        raise InsufficientPointsError("Pontos insuficientes para resgatar.")

    if not code:
        code = f"REDEEM:SYSTEM:{uuid4().hex}"

    return MovimentoPontos.objects.create(
        utilizador=utilizador,
        fidelidade=fidelidade,
        tipo=MovimentoPontos.Tipo.DEBITO_RES,
        status=MovimentoPontos.Status.CONFIRMADO,
        pontos=pontos,
        code=code,
        source=MovimentoPontos.Source.SYSTEM,
        criado_em=timezone.now(),
    )