# djangoapp/progresso/models/top_spender_award.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class TopSpenderAward(models.Model):
    # Example: "2026-02"
    period_key = models.CharField(max_length=7, unique=True)

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)

    total_cents = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        indexes = [
            models.Index(fields=["user", "period_key"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self) -> str:
        return f"TopSpender {self.period_key} user={self.user_id} total={self.total_cents}"