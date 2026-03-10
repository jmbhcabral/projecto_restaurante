# djangoapp/progresso/models/user_progress.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class UserProgress(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="progress",
    )

    # Total XP accumulated (never decreases in v1).
    xp_total = models.PositiveIntegerField(default=0)

    # Current level derived from xp_total.
    level = models.PositiveIntegerField(default=0, db_index=True)

    # Current badge identifier for UI.
    badge_code = models.SlugField(max_length=64, blank=True, default="")

    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["level", "xp_total"])]

    def __str__(self) -> str:
        return f"user={self.user_id} level={self.level} xp={self.xp_total}"