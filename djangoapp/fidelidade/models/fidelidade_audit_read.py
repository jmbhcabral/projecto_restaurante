# djangoapp/fidelidade/models/fidelidade_audit_read.py

from django.conf import settings
from django.db import models
from django.utils import timezone


class FidelidadeAuditRead(models.Model):
    class Action(models.TextChoices):
        STAFF_MOVEMENTS_VIEW = "STAFF_MOVEMENTS_VIEW", "Staff movements view"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fidelidade_audit_reads",
    )

    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="fidelidade_audit_read_targets",
    )

    action = models.CharField(max_length=50, choices=Action.choices)
    created_at = models.DateTimeField(default=timezone.now)

    # Optional metadata
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, null=True, blank=True)
    query = models.JSONField(default=dict, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["actor", "created_at"]),
            models.Index(fields=["target_user", "created_at"]),
            models.Index(fields=["action", "created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.action} actor={self.actor_id} target={self.target_user_id}"