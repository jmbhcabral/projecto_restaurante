# djangoapp/perfil/api/views/onboarding_optional.py
from __future__ import annotations

from django.db import transaction
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from djangoapp.fidelidade.constants import PROFILE_COMPLETED_BONUS
from djangoapp.perfil.models import Perfil
from djangoapp.perfil.services.onboarding_optional import (
    calc_optional_progress,
    optional_fields_state,
)
from djangoapp.perfil.services.onboarding_optional_award import (
    ensure_optional_onboarding_completed_and_rewarded,
)


class OnboardingOptionalCompleteApiView(APIView):
    """
    POST /api/onboarding/optional/complete/
    Claim optional onboarding reward when profile is 100% complete.
    """
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        with transaction.atomic():
            perfil = (
                Perfil.objects
                .select_for_update()
                .select_related("usuario")
                .get(usuario=request.user)
            )

            fields = optional_fields_state(perfil)
            missing = [k for k, ok in fields.items() if not ok]
            progress = calc_optional_progress(perfil)

            # English comment: if not complete, block reward claim
            if missing:
                print("Onboarding optional complete API view: Is missing.")
                print("Onboarding opcional incompleto.")
                print("missing: ", missing)
                print("progress: ", progress)
                print("onboarding_optional_completed: ", perfil.onboarding_optional_completed)
                return Response(
                    {
                        "detail": "Onboarding opcional incompleto.",
                        "optional_progress": progress,
                        "missing_fields": missing,
                        "onboarding_optional_completed": bool(perfil.onboarding_optional_completed),
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            result = ensure_optional_onboarding_completed_and_rewarded(
                perfil_id=perfil.id,
                reward_points_milli=1000,
            )

            print("Onboarding optional complete API view: Is complete.")
            print("Onboarding opcional completo.")
            print("result: ", result)
            print("awarded_now: ", result.awarded_now)
            print("reward_points_milli: ", result.reward_points_milli)
            print("code: ", result.reward_code)

        return Response(
            {
                "onboarding_optional_completed": True,
                "optional_progress": 100,
                "reward": {
                    "awarded": bool(result.awarded_now),
                    "points_milli": int(result.reward_points_milli) if result.awarded_now else 0,
                    "code": PROFILE_COMPLETED_BONUS,
                },
            },
            status=status.HTTP_200_OK,
        )