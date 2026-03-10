# djangoapp/progresso/tasks.py
from __future__ import annotations

from celery import shared_task

from djangoapp.progresso.services.leaderboard import generate_leaderboard_snapshot
from djangoapp.progresso.services.top_spender import award_top_spender_month


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=5)
def task_generate_monthly_leaderboard_snapshot(self) -> dict:
    # All purchases (no minimum): eligible_min_cents=0
    snap = generate_leaderboard_snapshot(
        period_kind="month",
        eligible_min_cents=0,
    )
    return {
        "snapshot_id": snap.id,
        "period_kind": snap.period_kind,
        "period_start": snap.period_start.isoformat(),
        "period_end": snap.period_end.isoformat(),
        "metric": snap.metric,
        "eligible_min_cents": int(snap.eligible_min_cents),
    }


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=5)
def task_award_top_spender_month(self) -> dict:
    # Winner absolute (#1) with 1-month cooldown (can't win consecutive months)
    res = award_top_spender_month(reward_points_milli=10000)
    return {
        "created": res.created,
        "period_key": res.period_key,
        "winner_user_id": res.winner_user_id,
        "winner_total_cents": res.winner_total_cents,
        "reason": res.reason,
    }