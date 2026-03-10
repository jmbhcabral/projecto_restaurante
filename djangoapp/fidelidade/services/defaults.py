# djangoapp/fidelidade/services/defaults.py
from __future__ import annotations

from django.db import transaction

from djangoapp.fidelidade.models import Fidelidade
from djangoapp.restau.models import Ementa

DEFAULT_FIDELIDADE_NAME = "DEFAULT"
DEFAULT_EMENTA_NAME = "DEFAULT"

# TODO: Change model field name to UNIQUE or add a unique constraint to the model.
@transaction.atomic
def get_or_create_default_ementa() -> Ementa:
    # Minimal safe ementa to keep legacy FK constraints satisfied.
    ementa, _ = Ementa.objects.get_or_create(
        nome=DEFAULT_EMENTA_NAME,
        defaults={
            "descricao": "Ementa default (auto)",
            "nome_campo_preco_selecionado": "preco_1",
        },
    )
    return ementa


@transaction.atomic
def get_default_fidelidade() -> Fidelidade:
    # Ensure a single default loyalty exists even if seed/admin wasn't applied.
    ementa = get_or_create_default_ementa()

    fidelidade, _ = Fidelidade.objects.get_or_create(
        nome=DEFAULT_FIDELIDADE_NAME,
        defaults={
            "desconto": 0,
            "ementa": ementa,
        },
    )
    return fidelidade