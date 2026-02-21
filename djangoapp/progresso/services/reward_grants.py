# djangoapp/progresso/services/reward_grants.py
from __future__ import annotations

from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.perfil.models import Perfil


@transaction.atomic
def grant_points_once(*, user, event_code: str, points_milli: int) -> bool:
    code = (event_code or "").strip()
    pts = int(points_milli or 0)

    if not code or pts <= 0:
        return False

    try:
        perfil = Perfil.objects.select_for_update().only("tipo_fidelidade_id").get(usuario=user)
    except Perfil.DoesNotExist:
        return False

    if not perfil.tipo_fidelidade_id:
        return False

    try:
        MovimentoPontos.objects.create(
            utilizador=user,
            fidelidade_id=perfil.tipo_fidelidade_id,
            tipo=MovimentoPontos.Tipo.CREDITO,
            status=MovimentoPontos.Status.CONFIRMADO,
            pontos_milli=pts,
            pontos = (Decimal(pts) / Decimal("1000")).quantize(Decimal("0.001")),  # legacy compat
            code=code,
            source=MovimentoPontos.Source.SYSTEM,
            executed_by=None,
            is_legacy=False,
            criado_em=timezone.now(),
        )
        return True
    except IntegrityError:
        return False