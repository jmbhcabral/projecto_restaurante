# djangoapp/fidelidade/services/loyalty_resolver.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional

from django.utils import timezone

from djangoapp.fidelidade.models import (
    LoyaltyPlan,
    LoyaltyPolicy,
    TimeWindow,
    UserEntitlement,
)


@dataclass(frozen=True)
class LoyaltyContext:
    plan: LoyaltyPlan
    policy: LoyaltyPolicy
    was_fallback: bool
    reason: str


def _is_within_window_like(days_of_week, start_time, end_time, starts_at, ends_at, is_active: bool, now: datetime) -> bool:
    """
    Generic time window check used by TimeWindow and TimeWindowRule.
    NOTE: requires_classes is not checked here (hook later).
    """
    if not is_active:
        return False

    if starts_at and now < starts_at:
        return False
    if ends_at and now > ends_at:
        return False

    days = days_of_week or []
    if days and now.weekday() not in days:
        return False

    if start_time and end_time:
        current_t = now.timetz() if hasattr(now, "timetz") else now.time()
        current_t = time(current_t.hour, current_t.minute, current_t.second)

        if start_time <= end_time:
            return start_time <= current_t <= end_time

        # Overnight
        return current_t >= start_time or current_t <= end_time

    return True


def _plan_has_matching_rule(plan: LoyaltyPlan, now: datetime) -> bool:
    """
    True if ANY active window rule matches now.
    """
    rules = list(plan.window_rules.all())
    for r in rules:
        if _is_within_window_like(
            days_of_week=r.days_of_week,
            start_time=r.start_time,
            end_time=r.end_time,
            starts_at=r.starts_at,
            ends_at=r.ends_at,
            is_active=r.is_active,
            now=now,
        ):
            return True
    return False


def _legacy_window_matches(window: TimeWindow, now: datetime) -> bool:
    return _is_within_window_like(
        days_of_week=window.days_of_week,
        start_time=window.start_time,
        end_time=window.end_time,
        starts_at=window.starts_at,
        ends_at=window.ends_at,
        is_active=window.is_active,
        now=now,
    )


def resolve_loyalty_context(user, now: Optional[datetime] = None) -> LoyaltyContext:
    now = now or timezone.now()

    default_plan = (
        LoyaltyPlan.objects.filter(kind=LoyaltyPlan.Kind.DEFAULT, is_active=True).first()
        or LoyaltyPlan.objects.get(code="DEFAULT", is_active=True)
    )

    entitlements = (
        UserEntitlement.objects.select_related(
            "plan",
            "plan__window",
            "plan__primary_policy",
            "plan__fallback_policy",
        )
        .prefetch_related("plan__window_rules")
        .filter(user=user, status=UserEntitlement.Status.ACTIVE)
        .order_by("-plan__priority", "-updated_at")
    )

    for ent in entitlements:
        if not ent.is_valid_now(now=now):
            continue

        plan = ent.plan

        # Prefer window rules if configured
        if plan.window_rules.exists():
            if _plan_has_matching_rule(plan, now):
                return LoyaltyContext(plan=plan, policy=plan.primary_policy, was_fallback=False, reason="within_rule")
            return LoyaltyContext(plan=plan, policy=plan.fallback_policy, was_fallback=True, reason="outside_rules")

        # Fallback to legacy single window
        if plan.window is None:
            return LoyaltyContext(plan=plan, policy=plan.primary_policy, was_fallback=False, reason="plan_no_window")

        if _legacy_window_matches(plan.window, now):
            return LoyaltyContext(plan=plan, policy=plan.primary_policy, was_fallback=False, reason="within_window")

        return LoyaltyContext(plan=plan, policy=plan.fallback_policy, was_fallback=True, reason="outside_window")

    return LoyaltyContext(plan=default_plan, policy=default_plan.primary_policy, was_fallback=False, reason="default")