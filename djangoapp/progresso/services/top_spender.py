# djangoapp/progresso/services/top_spender.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from djangoapp.progresso.models.leaderboard_entry import LeaderboardEntry
from djangoapp.progresso.models.leaderboard_snapshot import LeaderboardSnapshot
from djangoapp.progresso.models.top_spender_award import TopSpenderAward
from djangoapp.progresso.services.reward_grants import grant_points_once


@dataclass(frozen=True)
class AwardResult:
    created: bool
    period_key: str
    winner_user_id: int | None
    winner_total_cents: int
    reason: str


def _period_key_from_dt(dt: datetime) -> str:
    return f"{dt.year:04d}-{dt.month:02d}"


def _prev_month_period_key(period_key: str) -> str:
    year = int(period_key[:4])
    month = int(period_key[5:7])
    if month == 1:
        return f"{year - 1:04d}-12"
    return f"{year:04d}-{month - 1:02d}"


def _get_month_snapshot(*, now: datetime | None = None) -> LeaderboardSnapshot | None:
    now = now or timezone.now()

    # Find snapshot for current month window (same logic you used in leaderboard service)
    # We reuse resolve_period via leaderboard service to avoid duplicate logic.
    from djangoapp.progresso.services.leaderboard import resolve_period

    window = resolve_period("month", now=now)

    return LeaderboardSnapshot.objects.filter(
        period_kind="month",
        period_start=window.start,
        period_end=window.end,
        metric=LeaderboardSnapshot.Metric.SPEND_CENTS,
        eligible_min_cents=0,  # all purchases
    ).first()


@transaction.atomic
def award_top_spender_month(
    *,
    now: datetime | None = None,
    reward_points_milli: int = 5000,
) -> AwardResult:
    """
    Awards absolute winner for the month with a 1-month cooldown.
    Uses existing monthly leaderboard snapshot (eligible_min_cents=0).
    """
    now = now or timezone.now()
    snap = _get_month_snapshot(now=now)

    if not snap:
        return AwardResult(
            created=False,
            period_key=_period_key_from_dt(now),
            winner_user_id=None,
            winner_total_cents=0,
            reason="snapshot_missing",
        )

    period_key = _period_key_from_dt(snap.period_start)

    # Idempotency: only one award per month
    if TopSpenderAward.objects.filter(period_key=period_key).exists():
        existing = TopSpenderAward.objects.get(period_key=period_key)
        return AwardResult(
            created=False,
            period_key=period_key,
            winner_user_id=existing.user_id,
            winner_total_cents=int(existing.total_cents),
            reason="already_awarded",
        )

    prev_key = _prev_month_period_key(period_key)
    prev_award = TopSpenderAward.objects.filter(period_key=prev_key).first()
    prev_winner_id = prev_award.user_id if prev_award else None

    # Candidates ordered by rank then highest spend (rank ties can happen)
    candidates = (
        LeaderboardEntry.objects.filter(snapshot=snap)
        .order_by("rank", "-total_cents", "user_id")
        .select_related("user")
    )

    winner = None
    for entry in candidates:
        if prev_winner_id and entry.user_id == prev_winner_id:
            continue
        winner = entry
        break

    if not winner:
        # This only happens if everyone in the snapshot equals prev winner (impossible)
        return AwardResult(
            created=False,
            period_key=period_key,
            winner_user_id=None,
            winner_total_cents=0,
            reason="no_eligible_candidate",
        )

    TopSpenderAward.objects.create(
        period_key=period_key,
        user_id=winner.user_id,
        total_cents=int(winner.total_cents),
    )

    # Reward is credited as points with a unique code per period.
    event_code = f"TOP_SPENDER:{period_key}"
    grant_points_once(user=winner.user, event_code=event_code, points_milli=int(reward_points_milli))

    return AwardResult(
        created=True,
        period_key=period_key,
        winner_user_id=winner.user_id,
        winner_total_cents=int(winner.total_cents),
        reason="awarded",
    )