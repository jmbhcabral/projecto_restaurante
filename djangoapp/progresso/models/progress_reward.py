# djangoapp/progresso/models/progress_reward.py
from __future__ import annotations

from django.db import models


class ProgressReward(models.Model):
    class RewardType(models.TextChoices):
        POINTS = "POINTS", "Points"
        COUPON = "COUPON", "Coupon"   # future
        PERK = "PERK", "Perk"         # future

    level = models.OneToOneField(
        "progresso.AchievementLevel",
        on_delete=models.CASCADE,
        related_name="reward",
    )

    is_active = models.BooleanField(default=True)

    # Idempotency key stored in MovimentoPontos.code
    # (deduped by your existing unique constraint).
    event_code = models.CharField(max_length=80)

    reward_type = models.CharField(
        max_length=20,
        choices=RewardType.choices,
        default=RewardType.POINTS,
    )

    # English comment: milli-units (3dp). Example: 1.000 => 1000
    points_milli = models.BigIntegerField(default=0)

    meta = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.level.code} -> {self.event_code}"