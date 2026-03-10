# djangoapp/fidelidade/services/redeem_service.py
from __future__ import annotations

from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.ledger import get_available_points_milli
from djangoapp.fidelidade.models.legacy_models import Fidelidade
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos

User = get_user_model()


class InsufficientPointsError(Exception):
    pass


class RedeemDuplicateError(Exception):
    pass


def decimal_points_str_to_milli(value: str) -> int:
    """
    English comment:
    Convert a decimal points string (e.g. "1.990") into milli points (1990).
    Only use this for backward compatibility; prefer pontos_milli input.
    """
    v = (value or "").strip().replace(",", ".")
    if not v:
        return 0
    # Avoid float: split manually
    if "." not in v:
        return int(v) * 1000

    whole, frac = v.split(".", 1)
    frac = (frac + "000")[:3]  # pad/right-trim to 3 decimals
    sign = -1 if whole.startswith("-") else 1
    whole_i = abs(int(whole or "0"))
    frac_i = int(frac or "0")
    return sign * (whole_i * 1000 + frac_i)


@transaction.atomic
def redeem_points_staff(
    *,
    utilizador: User,
    executed_by: User,
    fidelidade_id: int,
    pontos_milli: int,
    code: str | None = None,
) -> MovimentoPontos:
    """Create a DEBITO_RES movement executed by staff (milli-points)."""
    fidelidade = Fidelidade.objects.get(pk=fidelidade_id)

    pontos_milli_int = int(pontos_milli)
    if pontos_milli_int <= 0:
        raise InsufficientPointsError("Pontos inválidos para resgatar.")

    available_milli = get_available_points_milli(utilizador, fidelidade=fidelidade)

    if pontos_milli_int > int(available_milli):
        raise InsufficientPointsError("Pontos insuficientes para resgatar.")

    if not code:
        code = f"REDEEM:STAFF:{uuid4().hex}"

    try:
        movement = MovimentoPontos.objects.create(
            utilizador=utilizador,
            fidelidade=fidelidade,
            tipo=MovimentoPontos.Tipo.DEBITO_RES,
            status=MovimentoPontos.Status.CONFIRMADO,

            # New source of truth
            pontos_milli=pontos_milli_int,

            # Optional legacy field: keep if you still expose pontos as Decimal somewhere
            # pontos=points_milli_to_decimal(pontos_milli_int),  # only if you kept helper in model/service

            code=code,
            source=MovimentoPontos.Source.STAFF,
            executed_by=executed_by,
            criado_em=timezone.now(),
        )
    except IntegrityError:
        raise RedeemDuplicateError("Um resgate com este código já foi registado.")

    return movement


@transaction.atomic
def redeem_points_system(
    *,
    utilizador: User,
    fidelidade_id: int,
    pontos_milli: int,
    code: str | None = None,
) -> MovimentoPontos:
    """System-initiated debit (rare), milli-points."""
    fidelidade = Fidelidade.objects.get(pk=fidelidade_id)

    pontos_milli_int = int(pontos_milli)
    if pontos_milli_int <= 0:
        raise InsufficientPointsError("Pontos inválidos para resgatar.")

    available_milli = get_available_points_milli(utilizador, fidelidade=fidelidade)

    if pontos_milli_int > int(available_milli):
        raise InsufficientPointsError("Pontos insuficientes para resgatar.")

    if not code:
        code = f"REDEEM:SYSTEM:{uuid4().hex}"

    try:
        return MovimentoPontos.objects.create(
            utilizador=utilizador,
            fidelidade=fidelidade,
            tipo=MovimentoPontos.Tipo.DEBITO_RES,
            status=MovimentoPontos.Status.CONFIRMADO,
            pontos_milli=pontos_milli_int,
            code=code,
            source=MovimentoPontos.Source.SYSTEM,
            criado_em=timezone.now(),
        )
    except IntegrityError:
        raise RedeemDuplicateError("Um resgate com este código já foi registado.")