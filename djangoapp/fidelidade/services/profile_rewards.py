# djangoapp/fidelidade/services/profile_rewards.py
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from djangoapp.fidelidade.constants import PROFILE_COMPLETED_BONUS
from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.perfil.models import Perfil


def _is_profile_complete(perfil: Perfil) -> bool:
    user = perfil.usuario
    return all(
        [
            bool((user.first_name or "").strip()),
            bool((user.last_name or "").strip()),
            bool((perfil.telemovel or "").strip()),
            bool(perfil.data_nascimento),
        ]
    )


@transaction.atomic
def try_award_profile_completed_bonus(perfil_id: int, pontos_milli: int = 1000) -> bool:
    perfil = (
        Perfil.objects.select_for_update()
        .select_related("usuario")
        .only(
            "id",
            "usuario__id",
            "usuario__first_name",
            "usuario__last_name",
            "telemovel",
            "data_nascimento",
            "tipo_fidelidade_id",
        )
        .get(id=perfil_id)
    )

    if not perfil.tipo_fidelidade_id:
        return False

    if not _is_profile_complete(perfil):
        return False

    pontos_milli_int = int(pontos_milli)
    if pontos_milli_int <= 0:
        return False

    obj, _ = MovimentoPontos.objects.get_or_create(
        utilizador=perfil.usuario,
        fidelidade_id=perfil.tipo_fidelidade_id,
        code=PROFILE_COMPLETED_BONUS,
        defaults={
            "tipo": MovimentoPontos.Tipo.CREDITO,
            "status": MovimentoPontos.Status.CONFIRMADO,
            "pontos_milli": pontos_milli_int,
            "pontos": (pontos_milli_int / 1000),
            "source": MovimentoPontos.Source.USER,
            "executed_by": None,
            "is_legacy": False,
            "criado_em": timezone.now(),
        },
    )
    return True