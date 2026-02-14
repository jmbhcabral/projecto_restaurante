# djangoapp/fidelidade/services/profile_rewards.py
from __future__ import annotations

from django.db import IntegrityError, transaction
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
    """
    Tries to award a one-time bonus when the profile becomes complete.
    Returns True if awarded, False otherwise.

    Points are stored in milli-units:
    - 1.000 points => 1000
    """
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

    # English comment: bonus only makes sense when user belongs to a loyalty program.
    if not perfil.tipo_fidelidade_id:
        return False

    if not _is_profile_complete(perfil):
        return False

    pontos_milli_int = int(pontos_milli)
    if pontos_milli_int <= 0:
        # English comment: defensive guard; bonus must be positive.
        return False

    try:
        MovimentoPontos.objects.create(
            utilizador=perfil.usuario,
            fidelidade_id=perfil.tipo_fidelidade_id,
            tipo=MovimentoPontos.Tipo.CREDITO,
            status=MovimentoPontos.Status.CONFIRMADO,
            pontos_milli=pontos_milli_int,
            # Optional legacy field for compatibility (can be removed later)
            pontos=(pontos_milli_int / 1000),
            code=PROFILE_COMPLETED_BONUS,
            source=MovimentoPontos.Source.USER,
            executed_by=None,
            is_legacy=False,
            criado_em=timezone.now(),
        )
        return True
    except IntegrityError:
        # UniqueConstraint hit -> already awarded
        return False