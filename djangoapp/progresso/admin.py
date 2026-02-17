# djangoapp/progresso/admin.py
from __future__ import annotations

from django.contrib import admin

from djangoapp.progresso.models.achievement_level import AchievementLevel
from djangoapp.progresso.models.leaderboard_entry import LeaderboardEntry
from djangoapp.progresso.models.leaderboard_snapshot import LeaderboardSnapshot
from djangoapp.progresso.models.progress_reward import ProgressReward
from djangoapp.progresso.models.top_spender_award import TopSpenderAward
from djangoapp.progresso.models.user_achievement import UserAchievement
from djangoapp.progresso.models.user_progress import UserProgress
from djangoapp.progresso.models.xp_grant import XpGrant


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
    ordering = ("-updated_at",)
    readonly_fields = ("created_at", "updated_at", "achieved_at")
    autocomplete_fields = ("user", "level")
    fieldsets = (
        ("Core", {"fields": ("user", "level", "status")}),
        ("Progress", {"fields": ("progress", "achieved_at")}),
        ("Data", {"fields": ("data",)}),
        ("Audit", {"fields": ("created_at", "updated_at")}),
    )


@admin.register(UserProgress)
class UserProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "level", "xp_total", "badge_code", "updated_at")
    list_filter = ("level",)
    search_fields = ("user__email", "user__username", "badge_code")
    ordering = ("-xp_total",)
    readonly_fields = ("created_at", "updated_at")
    autocomplete_fields = ("user",)
    fieldsets = (
        ("Core", {"fields": ("user", "level", "xp_total", "badge_code")}),
        ("Audit", {"fields": ("created_at", "updated_at")}),
    )


@admin.register(XpGrant)
class XpGrantAdmin(admin.ModelAdmin):
    list_display = ("user", "xp", "source_code", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__email", "user__username", "source_code")
    ordering = ("-created_at",)
    readonly_fields = ("created_at",)
    autocomplete_fields = ("user",)
    fieldsets = (
        ("Core", {"fields": ("user", "xp", "source_code")}),
        ("Audit", {"fields": ("created_at",)}),
    )

@admin.register(LeaderboardSnapshot)
class LeaderboardSnapshotAdmin(admin.ModelAdmin):
    list_display = ("period_kind", "period_start", "period_end", "metric", "eligible_min_cents", "generated_at")
    list_filter = ("period_kind", "metric")
    ordering = ("-generated_at",)
    readonly_fields = ("generated_at",)
    search_fields = ("period_kind", "metric")  # required for autocomplete
    fieldsets = (
        ("Period", {"fields": ("period_kind", "period_start", "period_end")}),
        ("Config", {"fields": ("metric", "eligible_min_cents")}),
        ("Audit", {"fields": ("generated_at",)}),
    )


@admin.register(LeaderboardEntry)
class LeaderboardEntryAdmin(admin.ModelAdmin):
    list_display = ("snapshot", "user", "rank", "percentile", "total_cents")
    list_filter = ("snapshot__period_kind",)
    search_fields = ("user__email", "user__username")
    ordering = ("snapshot", "rank")
    autocomplete_fields = ("user", "snapshot")


@admin.register(TopSpenderAward)
class TopSpenderAwardAdmin(admin.ModelAdmin):
    list_display = ("period_key", "user", "total_cents", "created_at")
    search_fields = ("period_key", "user__email", "user__username")
    ordering = ("-period_key",)
    autocomplete_fields = ("user",)