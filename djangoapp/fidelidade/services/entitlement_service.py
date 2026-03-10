# djangoapp/fidelidade/services/entitlement_service.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from djangoapp.fidelidade.models import LoyaltyPlan, UserEntitlement
from djangoapp.fidelidade.utils.academic_year import next_august_31

User = get_user_model()


@dataclass(frozen=True)
class AssignEntitlementResult:
    entitlement: UserEntitlement


@transaction.atomic
def assign_entitlement(
    *,
    user_id: int,
    plan_code: str,
    approved_by,
    proof_type: str,
    proof_ref: Optional[str] = None,
    valid_to: Optional[timezone.datetime] = None,
) -> AssignEntitlementResult:
    user = User.objects.get(pk=user_id)
    plan = LoyaltyPlan.objects.select_related("primary_policy", "fallback_policy", "window").get(
        code=plan_code, is_active=True
    )

    # Revoke other ACTIVE entitlements of the same kind (prevents duplicates on double-click)
    UserEntitlement.objects.filter(
        user=user,
        status=UserEntitlement.Status.ACTIVE,
        plan__kind=plan.kind,
    ).update(
        status=UserEntitlement.Status.REVOKED,
        revoked_reason="reassigned",
        approved_by=approved_by,
        updated_at=timezone.now(),
    )

    # Default validity rules based on plan kind
    if valid_to is None:
        if plan.kind == LoyaltyPlan.Kind.STUDENT:
            valid_to = next_august_31()
        else:
            # For partner/custom plans, validity can be open-ended until we have membership checks
            valid_to = None

    entitlement = UserEntitlement.objects.create(
        user=user,
        plan=plan,
        status=UserEntitlement.Status.ACTIVE,
        valid_from=timezone.now(),
        valid_to=valid_to,
        approved_by=approved_by,
        proof_type=proof_type,
        proof_ref=(proof_ref or None),
    )

    return AssignEntitlementResult(entitlement=entitlement)


@transaction.atomic
def revoke_entitlement(*, entitlement_id: int, approved_by, reason: str) -> None:
    ent = UserEntitlement.objects.select_for_update().get(pk=entitlement_id)
    ent.status = UserEntitlement.Status.REVOKED
    ent.revoked_reason = reason
    ent.approved_by = approved_by
    ent.updated_at = timezone.now()
    ent.save(update_fields=["status", "revoked_reason", "approved_by", "updated_at"])
