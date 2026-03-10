# djangoapp/progresso/models/leaderboard_entry.py
from __future__ import annotations

from django.conf import settings
from django.db import models


class LeaderboardEntry(models.Model):
    snapshot = models.ForeignKey(
        "progresso.LeaderboardSnapshot",
        on_delete=models.CASCADE,
        related_name="entries",
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)

    total_cents = models.PositiveIntegerField(default=0)

    # Rank starts at 1
    rank = models.PositiveIntegerField(db_index=True)

    # Percentile 0..100 (integer for UI). Example: 10 => top 10%
    percentile = models.PositiveSmallIntegerField(default=100)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["snapshot", "user"], name="uniq_leaderboard_entry_snapshot_user"),
        ]
        indexes = [
            models.Index(fields=["snapshot", "rank"]),
            models.Index(fields=["user", "snapshot"]),
        ]

    def __str__(self) -> str:
        return f"snapshot={self.snapshot_id} user={self.user_id} rank={self.rank}"