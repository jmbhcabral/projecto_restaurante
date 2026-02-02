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


def _normalize_numero_cliente(raw: str) -> Optional[str]:
    """
    Accept:
    - "CEW-123"
    - "123" -> "CEW-123"
    - "cew-123" -> "CEW-123"
    """
    s = (raw or "").strip()
    if not s:
        return None

    if s.upper().startswith(CLIENT_PREFIX):
        suffix = s[len(CLIENT_PREFIX):].strip()
        if suffix.isdigit():
            return f"{CLIENT_PREFIX}{suffix}"
        return s.upper()

    if s.isdigit():
        return f"{CLIENT_PREFIX}{s}"

    return None


def _phone_candidates(raw: str) -> set[str]:
    """
    PT normalization: accept:
    - 9 digits: 912345678
    - 351XXXXXXXXX (12 digits)
    Returns a set of candidates to match Perfil.telemovel.
    """
    phone = _digits_only(raw)
    if not phone:
        return set()

    candidates = {phone}

    # If it's 351 + 9 digits (12 total), add the 9-digit variant
    if phone.startswith("351") and len(phone) == 12:
        candidates.add(phone[3:])

    # If it's 9 digits, add the 351 prefix variant
    if len(phone) == 9:
        candidates.add(f"351{phone}")

    return candidates


def find_user_by_query(q: str) -> LookupHit:
    raw = (q or "").strip()
    if not raw:
        raise UserLookupNotFound("Query vazia.")

    # 1) numero_cliente
    numero_cliente = _normalize_numero_cliente(raw)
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
    candidates = _phone_candidates(raw)
    if candidates:
        perfil = (
            Perfil.objects
            .select_related("usuario", "tipo_fidelidade")
            .filter(telemovel__in=candidates)
            .first()
        )
        if perfil:
            return LookupHit(user=perfil.usuario, perfil=perfil)

    raise UserLookupNotFound("Cliente não encontrado.")