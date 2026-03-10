# djangoapp/perfil/services/onboarding_optional_award.py
from __future__ import annotations

from dataclasses import dataclass

from django.db import transaction

from djangoapp.fidelidade.constants import PROFILE_COMPLETED_BONUS
from djangoapp.fidelidade.services.ledger_service import get_user_default_fidelidade
from djangoapp.fidelidade.services.profile_rewards import (
    try_award_profile_completed_bonus,
)
from djangoapp.perfil.models import Perfil
from djangoapp.perfil.services.onboarding_optional import optional_fields_state


@dataclass(frozen=True)
class OptionalOnboardingAwardResult:
    completed: bool
    completed_now: bool
    awarded_now: bool
    reward_code: str
    reward_points_milli: int


@transaction.atomic
def ensure_optional_onboarding_completed_and_rewarded(
    *,
    perfil_id: int,
    reward_points_milli: int = 1000,
) -> OptionalOnboardingAwardResult:
    """
    English comment:
    - Computes optional onboarding completion based on current persisted values.
    - If complete, marks onboarding_optional_completed (one-way).
    - Tries to award profile completed bonus (idempotent).
    - Returns event-style fields (completed_now / awarded_now) for UI.
    """
    perfil = (
        Perfil.objects.select_for_update()
        .select_related("usuario")
        .only(
            "id",
            "usuario__first_name",
            "usuario__last_name",
            "telemovel",
            "data_nascimento",
            "onboarding_optional_completed",
        )
        .get(id=perfil_id)
    )

    fields = optional_fields_state(perfil)
    missing = [k for k, ok in fields.items() if not ok]
    is_complete = not bool(missing)

    completed_now = False
    if is_complete and not perfil.onboarding_optional_completed:
        perfil.onboarding_optional_completed = True
        perfil.save(update_fields=["onboarding_optional_completed"])
        completed_now = True

    awarded_now = False

    if not perfil.tipo_fidelidade_id:
        perfil.tipo_fidelidade = get_user_default_fidelidade()
        perfil.save(update_fields=["tipo_fidelidade"])

    if is_complete:
        awarded_now = try_award_profile_completed_bonus(
            perfil_id=perfil.id,
            pontos_milli=reward_points_milli,
        )
    print("try_award_profile_completed_bonus: ")
    print("awarded_now: ", awarded_now)
    print("reward_points_milli: ", reward_points_milli)
    print("is_complete: ", is_complete)
    print("awarded_now: ", awarded_now)
    print("reward_points_milli: ", reward_points_milli)
    print("reward_code: ", PROFILE_COMPLETED_BONUS)
    print("completed: ", bool(perfil.onboarding_optional_completed) if is_complete else False)
    print("completed_now: ", completed_now)
    return OptionalOnboardingAwardResult(
        completed=bool(perfil.onboarding_optional_completed) if is_complete else False,
        completed_now=completed_now,
        awarded_now=awarded_now,
        reward_code=PROFILE_COMPLETED_BONUS,
        reward_points_milli=int(reward_points_milli),
    )