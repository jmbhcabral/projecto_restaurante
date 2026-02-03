# djangoapp/progresso/admin.py
from __future__ import annotations

from django.contrib import admin

from djangoapp.progresso.models import AchievementLevel, ProgressReward, UserAchievement


class ProgressRewardInline(admin.StackedInline):
    model = ProgressReward
    extra = 0


@admin.register(AchievementLevel)
class AchievementLevelAdmin(admin.ModelAdmin):
    list_display = ("order", "code", "title", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("code", "title")
    ordering = ("order",)
    readonly_fields = ("created_at", "updated_at")
    inlines = [ProgressRewardInline]
    fieldsets = (
        ("Core", {"fields": ("order", "code", "title", "description", "is_active", "starts_at", "ends_at")}),
        ("Rule", {"fields": ("rule",)}),
        ("Meta", {"fields": ("meta",)}),
        ("Audit", {"fields": ("created_at", "updated_at")}),
    )


@admin.register(UserAchievement)
class UserAchievementAdmin(admin.ModelAdmin):
    list_display = ("user", "level", "status", "progress", "achieved_at", "updated_at")
    list_filter = ("status", "level")
    search_fields = ("user__email", "user__username", "level__code", "level__title")