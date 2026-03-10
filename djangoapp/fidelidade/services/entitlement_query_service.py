# djangoapp/fidelidade/services/entitlement_query_service.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from django.utils import timezone

from djangoapp.fidelidade.models import LoyaltyPlan, UserEntitlement


@dataclass(frozen=True)
class EffectiveEntitlement:
    entitlement: Optional[UserEntitlement]
    plan: LoyaltyPlan
    is_default: bool


def get_effective_plan_for_user(*, user) -> EffectiveEntitlement:
    # English comment: Pick the active entitlement if valid; otherwise fallback to DEFAULT plan.
    now = timezone.now()

    ent = (
        UserEntitlement.objects
        .select_related("plan")
        .filter(user=user, status=UserEntitlement.Status.ACTIVE)
        .order_by("-valid_from", "-id")
        .first()
    )

    if ent and ent.is_valid_now(now=now):
        return EffectiveEntitlement(entitlement=ent, plan=ent.plan, is_default=False)

    default_plan = (
        LoyaltyPlan.objects
        .filter(kind=LoyaltyPlan.Kind.DEFAULT, is_active=True)
        .order_by("-priority", "code")
        .first()
    )
    if not default_plan:
        # Hard fail because without a DEFAULT plan we can't compute a safe fallback.
        raise RuntimeError("Missing active DEFAULT LoyaltyPlan.")

    return EffectiveEntitlement(entitlement=None, plan=default_plan, is_default=True)