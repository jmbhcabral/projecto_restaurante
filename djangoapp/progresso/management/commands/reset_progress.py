# djangoapp/progress/management/commands/reset_progress.py

from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from djangoapp.progresso.models import AchievementLevel, ProgressReward, UserAchievement


class Command(BaseCommand):
    help = "Dev only: delete all progress catalog + user progress."

    @transaction.atomic
    def handle(self, *args, **options):
        # English comment: Delete children first to avoid FK constraints.
        ua_count, _ = UserAchievement.objects.all().delete()
        rw_count, _ = ProgressReward.objects.all().delete()
        lvl_count, _ = AchievementLevel.objects.all().delete()

        self.stdout.write(self.style.SUCCESS(f"Deleted UserAchievement rows: {ua_count}"))
        self.stdout.write(self.style.SUCCESS(f"Deleted ProgressReward rows: {rw_count}"))
        self.stdout.write(self.style.SUCCESS(f"Deleted AchievementLevel rows: {lvl_count}"))