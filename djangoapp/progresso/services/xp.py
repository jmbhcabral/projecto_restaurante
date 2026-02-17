# djangoapp/progresso/services/xp.py
from __future__ import annotations

from django.db import IntegrityError, transaction
from django.utils import timezone

from djangoapp.progresso.models.user_progress import UserProgress
from djangoapp.progresso.models.xp_grant import XpGrant
from djangoapp.progresso.services.levels import (
    LEVEL_UP_REWARDS_MILLI,
    badge_for_level,
    compute_level,
)
from djangoapp.progresso.services.reward_grants import grant_points_once

MIN_ELIGIBLE_CENTS_FOR_DOUBLE_XP = 700  # 7,00€


def compute_purchase_xp(purchase_total_cents: int) -> int:
    """
    XP rule:
    - Base: 1 XP per 1€ spent (floor).
    - Multiplier: 2x if purchase_total_cents >= 7,00€.
    """
    cents = int(purchase_total_cents or 0)
    if cents <= 0:
        return 0

    base_xp = cents // 100  # 1 XP per euro
    if base_xp <= 0:
        return 0

    mult = 2 if cents >= MIN_ELIGIBLE_CENTS_FOR_DOUBLE_XP else 1
    return int(base_xp * mult)


@transaction.atomic
def grant_xp_for_purchase(*, user, purchase_code: str, purchase_total_cents: int) -> dict:
    """
    Idempotent XP grant for a purchase.
    purchase_code should be MovimentoPontos.code (e.g. "PURCHASE:uuid").
    """
    code = (purchase_code or "").strip()
    if not code:
        return {"granted": False, "reason": "missing_purchase_code"}

    xp = compute_purchase_xp(purchase_total_cents)
    if xp <= 0:
        return {"granted": False, "reason": "zero_xp", "xp": 0}

    # 1) Ledger entry for idempotency
    try:
        XpGrant.objects.create(user=user, source_code=code, xp=xp, created_at=timezone.now())
    except IntegrityError:
        return {"granted": False, "reason": "duplicate", "xp": 0}

    # 2) Update aggregated progress
    prog, _ = UserProgress.objects.select_for_update().get_or_create(user=user)
    old_level = int(prog.level)
    prog.xp_total = int(prog.xp_total) + int(xp)

    new_level = compute_level(prog.xp_total)
    prog.level = new_level
    prog.badge_code = badge_for_level(new_level)
    prog.save(update_fields=["xp_total", "level", "badge_code", "updated_at"])

    # 3) Grant small monetary bonuses on level-up (idempotent via MovimentoPontos.code)
    level_ups: list[dict] = []
    if new_level > old_level:
        for lvl in range(old_level + 1, new_level + 1):
            pts_milli = int(LEVEL_UP_REWARDS_MILLI.get(lvl, 0))
            if pts_milli > 0:
                event_code = f"LEVEL_UP:L{lvl}"
                ok = grant_points_once(user=user, event_code=event_code, points_milli=pts_milli)
                level_ups.append({"level": lvl, "points_milli": pts_milli, "granted": ok})
            else:
                level_ups.append({"level": lvl, "points_milli": 0, "granted": False})

    return {
        "granted": True,
        "xp": xp,
        "old_level": old_level,
        "new_level": new_level,
        "level_ups": level_ups,
        "xp_total": int(prog.xp_total),
    }