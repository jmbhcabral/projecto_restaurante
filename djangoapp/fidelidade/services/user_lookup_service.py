# djangoapp/fidelidade/services/user_lookup_service.py
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from django.contrib.auth import get_user_model

from djangoapp.perfil.models import Perfil

User = get_user_model()

CLIENT_PREFIX = "CEW-"


class UserLookupNotFound(Exception):
    pass


@dataclass(frozen=True)
class LookupHit:
    user: User
    perfil: Perfil


def _digits_only(value: str) -> str:
    # Keep only digits (e.g. "+351 912 345 678" -> "351912345678")
    return re.sub(r"\D+", "", value or "")


def find_user_by_query(q: str) -> LookupHit:
    raw = (q or "").strip()
    print(raw)
    if not raw:
        raise UserLookupNotFound("Query vazia.")

    # 1) numero_cliente
    numero_cliente: Optional[str] = None
    if raw.upper().startswith(CLIENT_PREFIX):
        numero_cliente = raw.upper()
    elif raw.isdigit():
        numero_cliente = f"{CLIENT_PREFIX}{raw}"

    if numero_cliente:
        perfil = (
            Perfil.objects
            .select_related("usuario", "tipo_fidelidade")
            .filter(numero_cliente=numero_cliente)
            .first()
        )
        if perfil:
            return LookupHit(user=perfil.usuario, perfil=perfil)

    # 2) email
    if "@" in raw:
        user = User.objects.filter(email__iexact=raw).first()
        if user:
            perfil = (
                Perfil.objects
                .select_related("usuario", "tipo_fidelidade")
                .filter(usuario=user)
                .first()
            )
            if perfil:
                return LookupHit(user=user, perfil=perfil)

    # 3) telemovel (Perfil.telemovel)
    phone = _digits_only(raw)
    if phone:
        # PT normalization: accept 9 digits or 351XXXXXXXXX
        candidates = {phone}
        if phone.startswith("351") and len(phone) == 12:
            candidates.add(phone[3:])  # "3519xxxxxxxx" -> "9xxxxxxxx"
        if len(phone) == 9:
            candidates.add(f"351{phone}")

        perfil = (
            Perfil.objects
            .select_related("usuario", "tipo_fidelidade")
            .filter(telemovel__in=candidates)
            .first()
        )
        if perfil:
            return LookupHit(user=perfil.usuario, perfil=perfil)

    raise UserLookupNotFound("Cliente não encontrado.")