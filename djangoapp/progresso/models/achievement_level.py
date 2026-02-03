# djangoapp/progresso/models/achievement_level.py
from __future__ import annotations

from django.db import models


class AchievementLevel(models.Model):
    starts_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Se definido, só conta eventos após esta data.",
    )
    ends_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Se definido, deixa de contar eventos após esta data.",
    )
    # stable identifier managed in admin.
    code = models.SlugField(max_length=64, unique=True)

    # progression order.
    order = models.PositiveIntegerField(db_index=True)

    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    is_active = models.BooleanField(default=True)

    # rule config, e.g. {"type":"profile_completed"} or {"type":"purchase_count","min":1}
    rule = models.JSONField(default=dict, blank=True)

    # UI/meta config (icon, color, etc.)
    meta = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order"]
        indexes = [models.Index(fields=["is_active", "order"])]

    def __str__(self) -> str:
        return f"[{self.order}] {self.title}"