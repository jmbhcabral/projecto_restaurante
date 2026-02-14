# djangoapp/fidelidade/models/loyalty.py
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class LoyaltyPolicy(models.Model):
    """
    Calculation policy applied at purchase-time.
    Example: cashback_rate_milli=70 means 7.0%.
    """

    class Meta:
        verbose_name = "Loyalty Policy"
        verbose_name_plural = "Loyalty Policies"

    code = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=160)

    cashback_rate_milli = models.PositiveIntegerField(default=0)
    xp_multiplier_milli = models.PositiveIntegerField(default=1000)  # 1000 == 1.0x

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.code} ({self.cashback_rate_milli}‰)"


class TimeWindow(models.Model):
    """
    Eligibility window: days + time range, optionally requiring classes to exist.
    days_of_week stored as ints 0..6 (Mon..Sun).
    """

    class Meta:
        verbose_name = "Time Window"
        verbose_name_plural = "Time Windows"

    code = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=160)

    timezone = models.CharField(max_length=64, default="Europe/Lisbon")

    # Example: [0,1,2,3,4] for Mon..Fri
    days_of_week = models.JSONField(default=list, blank=True)

    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    # Optional campaign limits
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    requires_classes = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.code


class LoyaltyPlan(models.Model):
    """
    User-facing plan (segment): DEFAULT / STUDENT / PARTNER_...
    Plan points to a primary policy and a fallback policy.
    If a window is set, primary applies inside window; fallback applies otherwise.
    """

    class Meta:
        verbose_name = "Loyalty Plan"
        verbose_name_plural = "Loyalty Plans"

    class Kind(models.TextChoices):
        DEFAULT = "default", "Default"
        STUDENT = "student", "Student"
        PARTNER = "partner", "Partner"
        CUSTOM = "custom", "Custom"

    code = models.SlugField(max_length=64, unique=True)
    title = models.CharField(max_length=160)

    kind = models.CharField(
        max_length=16,
        choices=Kind.choices,
        default=Kind.CUSTOM,
        db_index=True,
        help_text="Plan category used for default validity rules (e.g., student until 31/08).",
    )

    priority = models.IntegerField(default=0)  # Higher wins (STUDENT > PARTNER > DEFAULT)

    window = models.ForeignKey(
        TimeWindow,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="plans",
    )

    primary_policy = models.ForeignKey(
        LoyaltyPolicy,
        on_delete=models.PROTECT,
        related_name="primary_for_plans",
    )
    fallback_policy = models.ForeignKey(
        LoyaltyPolicy,
        on_delete=models.PROTECT,
        related_name="fallback_for_plans",
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.code


class UserEntitlement(models.Model):
    """
    Assignment of a plan to a user, with validity and audit/proof.
    Keep history by expiring/revoking, not deleting.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        EXPIRED = "expired", "Expired"
        REVOKED = "revoked", "Revoked"

    class ProofType(models.TextChoices):
        SCHOOL_CARD = "school_card", "School card"
        PARTNER_CARD = "partner_card", "Partner card"
        IMPORT = "import", "Import"
        STAFF = "staff", "Staff"
        OTHER = "other", "Other"

    class Meta:
        verbose_name = "User Entitlement"
        verbose_name_plural = "User Entitlements"
        indexes = [
            models.Index(fields=["user", "status", "valid_from", "valid_to"]),
            models.Index(fields=["plan", "status"]),
        ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="loyalty_entitlements",
    )
    plan = models.ForeignKey(
        LoyaltyPlan,
        on_delete=models.PROTECT,
        related_name="user_entitlements",
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    valid_from = models.DateTimeField(default=timezone.now)
    valid_to = models.DateTimeField(null=True, blank=True)

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="approved_loyalty_entitlements",
    )

    proof_type = models.CharField(
        max_length=24,
        choices=ProofType.choices,
        default=ProofType.STAFF,
    )
    proof_ref = models.CharField(
        max_length=128,
        null=True,
        blank=True,
        help_text="Optional reference: member number, document reference, etc.",
    )

    revoked_reason = models.CharField(max_length=255, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_valid_now(self, now=None) -> bool:
        """
        Lightweight check for entitlement validity.
        """
        now = now or timezone.now()
        if self.status != self.Status.ACTIVE:
            return False
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_to and now > self.valid_to:
            return False
        return True

    def __str__(self) -> str:
        return f"{self.user_id} -> {self.plan.code} ({self.status})"


class TimeWindowRule(models.Model):
    """
    Multiple time window rules per plan.
    If any rule matches, the plan's primary policy applies.
    """

    class Meta:
        verbose_name = "Time Window Rule"
        verbose_name_plural = "Time Window Rules"
        indexes = [
            models.Index(fields=["plan", "is_active"]),
        ]

    plan = models.ForeignKey(
        LoyaltyPlan,
        on_delete=models.CASCADE,
        related_name="window_rules",
    )

    title = models.CharField(max_length=160)

    timezone = models.CharField(max_length=64, default="Europe/Lisbon")

    # Example: [1,2,3] for Tue..Thu
    days_of_week = models.JSONField(default=list, blank=True)

    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)

    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)

    requires_classes = models.BooleanField(default=False)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.plan.code} :: {self.title}"