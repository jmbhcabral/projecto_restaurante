# djangoapp/fidelidade/services/entitlement_flags.py
from __future__ import annotations

from django.db import models
from django.utils import timezone

from djangoapp.fidelidade.models.loyalty import LoyaltyPlan, UserEntitlement


def has_active_student_entitlement(user, now=None) -> bool:
    now = now or timezone.now()
    return UserEntitlement.objects.filter(
        user=user,
        status=UserEntitlement.Status.ACTIVE,
        plan__kind=LoyaltyPlan.Kind.STUDENT,
        valid_from__lte=now,
    ).filter(
        models.Q(valid_to__isnull=True) | models.Q(valid_to__gte=now)
    ).exists()