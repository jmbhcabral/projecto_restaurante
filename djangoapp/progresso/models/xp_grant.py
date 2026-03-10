# djangoapp/progresso/models/xp_grant.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class XpGrant(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="xp_grants",
    )

    # Idempotency key, typically MovimentoPontos.code like "PURCHASE:uuid".
    source_code = models.CharField(max_length=80)

    xp = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "source_code"],
                name="uniq_xp_grant_user_source_code",
            )
        ]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["source_code"]),
        ]

    def __str__(self) -> str:
        return f"user={self.user_id} xp={self.xp} source={self.source_code}"