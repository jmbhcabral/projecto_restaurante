# djangoapp/fidelidade/services/expiracao_service.py
from __future__ import annotations

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.ledger import (
    get_days_to_expiry,
    get_expiry_date,
    get_ledger_balance,
)
from djangoapp.fidelidade.models import MovimentoPontos
from djangoapp.fidelidade.services.ledger_service import (
    get_user_default_fidelidade,
)


def expirar_saldo_utilizador(utilizador, dias_inatividade: int = 45) -> bool:
    """Expire user's loyalty balance after inactivity period."""
    fidelidade = get_user_default_fidelidade(utilizador)
    if fidelidade is None:
        return False

    saldo_atual = Decimal(str(get_ledger_balance(utilizador, fidelidade=fidelidade))).quantize(
        Decimal("0.001")
    )
    if saldo_atual <= Decimal("0.000"):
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
                pontos=saldo_atual,
                code=code,
                source=MovimentoPontos.Source.SYSTEM,
                criado_em=timezone.now(),
            )
    except IntegrityError:
        # Already expired for this expiry cycle
        return False

    return True