# djangoapp/progresso/management/commands/generate_leaderboard.py
from __future__ import annotations

from django.core.management.base import BaseCommand

from djangoapp.progresso.services.leaderboard import generate_leaderboard_snapshot


class Command(BaseCommand):
    help = "Generate leaderboard snapshots (week/month/year)."

    def add_arguments(self, parser):
        parser.add_argument("--period", type=str, default="month", choices=["week", "month", "year"])
        parser.add_argument("--eligible-min-cents", type=int, default=0)

    def handle(self, *args, **options):
        period = options["period"]
        eligible_min_cents = int(options["eligible_min_cents"] or 0)

        snap = generate_leaderboard_snapshot(period_kind=period, eligible_min_cents=eligible_min_cents)
        self.stdout.write(self.style.SUCCESS(f"Leaderboard generated: id={snap.id} period={period}"))