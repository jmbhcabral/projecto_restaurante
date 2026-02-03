# djangoapp/progresso/models/user_achievement.py

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from .achievement_level import AchievementLevel


class AchievementStatus(models.TextChoices):
    LOCKED = "locked", "Locked"
    IN_PROGRESS = "in_progress", "In progress"
    ACHIEVED = "achieved", "Achieved"


class UserAchievement(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    level = models.ForeignKey(AchievementLevel, on_delete=models.CASCADE)

    status = models.CharField(
        max_length=20,
        choices=AchievementStatus.choices,
        default=AchievementStatus.LOCKED,
        db_index=True,
    )

    progress = models.PositiveIntegerField(default=0)
    achieved_at = models.DateTimeField(null=True, blank=True)
    data = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "level")]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["level", "status"]),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} -> {self.level.code} ({self.status})"