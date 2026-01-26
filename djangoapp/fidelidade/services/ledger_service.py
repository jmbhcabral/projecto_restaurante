# djangoapp/fidelidade/services/ledger_service.py
from __future__ import annotations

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