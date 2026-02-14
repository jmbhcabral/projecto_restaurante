# djangoapp/fidelidade/services/expiracao_service.py
from __future__ import annotations

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.ledger import (
    get_days_to_expiry,
    get_expiry_date,
    get_ledger_balance_milli,
)
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.fidelidade.services.ledger_service import get_user_default_fidelidade


def _milli_to_decimal_points(milli: int) -> Decimal:
    # English comment: Convert milli int -> Decimal points (3dp).
    return (Decimal(int(milli)) / Decimal("1000")).quantize(Decimal("0.001"))


def expirar_saldo_utilizador(utilizador, dias_inatividade: int = 45) -> bool:
    """Expire user's loyalty balance after inactivity period."""
    fidelidade = get_user_default_fidelidade(utilizador)
    if fidelidade is None:
        return False

    saldo_atual_milli = int(get_ledger_balance_milli(utilizador, fidelidade=fidelidade))
    if saldo_atual_milli <= 0:
        return False

    dias_para_expirar = get_days_to_expiry(
        utilizador,
        dias_inatividade=dias_inatividade,
        fidelidade=fidelidade,
    )
    if dias_para_expirar is None or dias_para_expirar > 0:
        return False

    expiry_date = get_expiry_date(
        utilizador,
        dias_inatividade=dias_inatividade,
        fidelidade=fidelidade,
    )
    if not expiry_date:
        return False

    # English comment:
    # Idempotency key based on the actual expiry date for this fidelidade.
    code = f"EXPIRATION:INACTIVE:{dias_inatividade}:{fidelidade.id}:{expiry_date.isoformat()}"

    try:
        with transaction.atomic():
            MovimentoPontos.objects.create(
                utilizador=utilizador,
                fidelidade=fidelidade,
                tipo=MovimentoPontos.Tipo.DEBITO_EXP,
                status=MovimentoPontos.Status.CONFIRMADO,

                # New source of truth
                pontos_milli=saldo_atual_milli,

                # Optional legacy field for compatibility
                pontos=_milli_to_decimal_points(saldo_atual_milli),

                code=code,
                source=MovimentoPontos.Source.SYSTEM,
                criado_em=timezone.now(),
            )
    except IntegrityError:
        # Already expired for this expiry cycle
        return False

    return True