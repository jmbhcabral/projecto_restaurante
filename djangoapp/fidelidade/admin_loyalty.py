# djangoapp/fidelidade/admin_loyalty.py
from __future__ import annotations

from django.contrib import admin

from djangoapp.fidelidade.models import (
    LoyaltyPlan,
    LoyaltyPolicy,
    TimeWindow,
    TimeWindowRule,
    UserEntitlement,
)


@admin.register(LoyaltyPolicy)
class LoyaltyPolicyAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "cashback_rate_milli", "xp_multiplier_milli", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("code", "title")
    ordering = ("code",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(TimeWindow)
class TimeWindowAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "timezone", "is_active", "updated_at")
    list_filter = ("is_active", "timezone")
    search_fields = ("code", "title")
    ordering = ("code",)
    readonly_fields = ("created_at", "updated_at")


class TimeWindowRuleInline(admin.StackedInline):
    model = TimeWindowRule
    extra = 0
    fields = (
        "title",
        "timezone",
        "days_of_week",
        "start_time",
        "end_time",
        "starts_at",
        "ends_at",
        "requires_classes",
        "is_active",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(LoyaltyPlan)
class LoyaltyPlanAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "kind", "priority", "primary_policy", "fallback_policy", "is_active", "updated_at")
    list_filter = ("is_active", "kind")
    search_fields = ("code", "title")
    ordering = ("-priority", "code")
    readonly_fields = ("created_at", "updated_at")
    inlines = [TimeWindowRuleInline]
    fieldsets = (
        ("Core", {"fields": ("code", "title", "kind", "priority", "is_active")}),
        ("Policies", {"fields": ("primary_policy", "fallback_policy")}),
        ("Legacy (optional)", {"fields": ("window",)}),
        ("Audit", {"fields": ("created_at", "updated_at")}),
    )


@admin.register(TimeWindowRule)
class TimeWindowRuleAdmin(admin.ModelAdmin):
    list_display = ("plan", "title", "timezone", "is_active", "updated_at")
    list_filter = ("is_active", "timezone", "plan")
    search_fields = ("title", "plan__code", "plan__title")
    ordering = ("plan__code", "-updated_at")
    readonly_fields = ("created_at", "updated_at")


@admin.register(UserEntitlement)
class UserEntitlementAdmin(admin.ModelAdmin):
    list_display = ("user", "plan", "status", "valid_from", "valid_to", "approved_by", "proof_type", "updated_at")
    list_filter = ("status", "plan", "proof_type")
    search_fields = ("user__username", "user__email", "plan__code", "proof_ref")
    ordering = ("-updated_at",)
    readonly_fields = ("created_at", "updated_at")