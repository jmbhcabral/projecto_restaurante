# djangoapp/progresso/services/leaderboard.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos
from djangoapp.progresso.models.leaderboard_entry import LeaderboardEntry
from djangoapp.progresso.models.leaderboard_snapshot import LeaderboardSnapshot

User = get_user_model()


@dataclass(frozen=True)
class PeriodWindow:
    start: datetime
    end: datetime


def _start_of_week(dt: datetime) -> datetime:
    # Monday 00:00 (ISO)
    dt0 = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    return dt0 - timedelta(days=dt0.weekday())


def _start_of_month(dt: datetime) -> datetime:
    return dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _start_of_year(dt: datetime) -> datetime:
    return dt.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)


def resolve_period(kind: str, *, now: datetime | None = None) -> PeriodWindow:
    now = now or timezone.now()
    kind = (kind or "").strip().lower()

    if kind == "week":
        start = _start_of_week(now)
        end = start + timedelta(days=7)
        return PeriodWindow(start=start, end=end)

    if kind == "month":
        start = _start_of_month(now)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)
        return PeriodWindow(start=start, end=end)

    if kind == "year":
        start = _start_of_year(now)
        end = start.replace(year=start.year + 1)
        return PeriodWindow(start=start, end=end)

    raise ValueError(f"Unsupported period kind: {kind}")


def _purchase_qs(*, start: datetime, end: datetime, eligible_min_cents: int) :
    # Only purchases (CREDIT) with purchase_total_cents.
    qs = MovimentoPontos.objects.filter(
        status=MovimentoPontos.Status.CONFIRMADO,
        tipo=MovimentoPontos.Tipo.CREDITO,
        purchase_total_cents__isnull=False,
        code__startswith="PURCHASE:",
        criado_em__gte=start,
        criado_em__lt=end,
    )
    if eligible_min_cents and eligible_min_cents > 0:
        qs = qs.filter(purchase_total_cents__gte=int(eligible_min_cents))
    return qs


@transaction.atomic
def generate_leaderboard_snapshot(
    *,
    period_kind: str,
    now: datetime | None = None,
    eligible_min_cents: int = 0,
) -> LeaderboardSnapshot:
    """
    Generates a snapshot and entries for a given period.
    Uses all purchases by default (eligible_min_cents=0).
    """
    window = resolve_period(period_kind, now=now)

    snapshot, _ = LeaderboardSnapshot.objects.update_or_create(
        period_kind=period_kind,
        period_start=window.start,
        period_end=window.end,
        metric=LeaderboardSnapshot.Metric.SPEND_CENTS,
        eligible_min_cents=int(eligible_min_cents or 0),
        defaults={"generated_at": timezone.now()},
    )

    # Rebuild entries for this snapshot (simple + safe).
    LeaderboardEntry.objects.filter(snapshot=snapshot).delete()

    qs = _purchase_qs(start=window.start, end=window.end, eligible_min_cents=snapshot.eligible_min_cents)

    # Aggregate spend per user.
    rows = (
        qs.values("utilizador_id")
        .annotate(total=Sum("purchase_total_cents"))
        .order_by("-total", "utilizador_id")
    )

    totals = [(r["utilizador_id"], int(r["total"] or 0)) for r in rows]
    n = len(totals)

    if n == 0:
        return snapshot

    # Create leaderboard entries with rank + percentile.
    entries: list[LeaderboardEntry] = []
    rank = 0
    last_total = None
    seen = 0

    for user_id, total_cents in totals:
        seen += 1
        if last_total is None or total_cents != last_total:
            rank = seen
            last_total = total_cents

        percentile = int((rank / n) * 100)
        percentile = max(1, min(100, percentile))

        entries.append(
            LeaderboardEntry(
                snapshot=snapshot,
                user_id=user_id,
                total_cents=total_cents,
                rank=rank,
                percentile=percentile,
            )
        )

    LeaderboardEntry.objects.bulk_create(entries, batch_size=1000)

    return snapshot


def get_user_rank(
    *,
    user,
    period_kind: str,
    now: datetime | None = None,
    eligible_min_cents: int = 0,
) -> dict:
    """
    Returns user's leaderboard entry for the latest snapshot (generate if missing).
    """
    window = resolve_period(period_kind, now=now)

    snapshot = LeaderboardSnapshot.objects.filter(
        period_kind=period_kind,
        period_start=window.start,
        period_end=window.end,
        metric=LeaderboardSnapshot.Metric.SPEND_CENTS,
        eligible_min_cents=int(eligible_min_cents or 0),
    ).first()

    if not snapshot:
        snapshot = generate_leaderboard_snapshot(period_kind=period_kind, now=now, eligible_min_cents=eligible_min_cents)

    entry = LeaderboardEntry.objects.filter(snapshot=snapshot, user=user).first()
    if not entry:
        return {
            "period_kind": snapshot.period_kind,
            "period_start": snapshot.period_start,
            "period_end": snapshot.period_end,
            "rank": None,
            "percentile": None,
            "total_cents": 0,
            "users_count": snapshot.entries.count(),
        }

    return {
        "period_kind": snapshot.period_kind,
        "period_start": snapshot.period_start,
        "period_end": snapshot.period_end,
        "rank": int(entry.rank),
        "percentile": int(entry.percentile),
        "total_cents": int(entry.total_cents),
        "users_count": snapshot.entries.count(),
    }


def get_top(
    *,
    period_kind: str,
    limit: int = 10,
    now: datetime | None = None,
    eligible_min_cents: int = 0,
) -> dict:
    window = resolve_period(period_kind, now=now)

    snapshot = LeaderboardSnapshot.objects.filter(
        period_kind=period_kind,
        period_start=window.start,
        period_end=window.end,
        metric=LeaderboardSnapshot.Metric.SPEND_CENTS,
        eligible_min_cents=int(eligible_min_cents or 0),
    ).first()

    if not snapshot:
        snapshot = generate_leaderboard_snapshot(period_kind=period_kind, now=now, eligible_min_cents=eligible_min_cents)

    limit = max(1, min(100, int(limit or 10)))

    entries = (
        LeaderboardEntry.objects.filter(snapshot=snapshot)
        .select_related("user")
        .order_by("rank", "-total_cents")[:limit]
    )

    items = []
    for e in entries:
        items.append(
            {
                "user_id": e.user_id,
                "rank": int(e.rank),
                "percentile": int(e.percentile),
                "total_cents": int(e.total_cents),
            }
        )

    return {
        "period_kind": snapshot.period_kind,
        "period_start": snapshot.period_start,
        "period_end": snapshot.period_end,
        "users_count": snapshot.entries.count(),
        "items": items,
    }