# djangoapp/fidelidade/services/defaults.py
from __future__ import annotations

from djangoapp.fidelidade.models import Fidelidade

DEFAULT_FIDELIDADE_NAME = "DEFAULT"


def get_default_fidelidade() -> Fidelidade:
    # English comment: Central lookup for the system default loyalty type (seeded via migration).
    return Fidelidade.objects.get(nome=DEFAULT_FIDELIDADE_NAME)