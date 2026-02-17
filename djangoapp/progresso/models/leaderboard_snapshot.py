# djangoapp/progresso/models/leaderboard_snapshot.py
from __future__ import annotations

from django.db import models
from django.utils import timezone


class LeaderboardSnapshot(models.Model):
    class PeriodKind(models.TextChoices):
        WEEK = "week", "Week"
        MONTH = "month", "Month"
        YEAR = "year", "Year"

    class Metric(models.TextChoices):
        SPEND_CENTS = "spend_cents", "Spend (cents)"

    period_kind = models.CharField(max_length=10, choices=PeriodKind.choices)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()

    metric = models.CharField(max_length=20, choices=Metric.choices, default=Metric.SPEND_CENTS)

    # All purchases included (no minimum). Keep field for future flexibility.
    eligible_min_cents = models.PositiveIntegerField(default=0)

    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["period_kind", "period_start", "period_end", "metric", "eligible_min_cents"],
                name="uniq_leaderboard_snapshot_period_metric",
            )
        ]
        indexes = [
            models.Index(fields=["period_kind", "period_start", "period_end"]),
            models.Index(fields=["generated_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.period_kind} {self.period_start.date()} metric={self.metric}"