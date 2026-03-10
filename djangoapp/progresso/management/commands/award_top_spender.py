# djangoapp/progresso/management/commands/award_top_spender.py
from __future__ import annotations

from django.core.management.base import BaseCommand

from djangoapp.progresso.services.top_spender import award_top_spender_month


class Command(BaseCommand):
    help = "Award monthly top spender winner (absolute #1 with 1-month cooldown)."

    def add_arguments(self, parser):
        parser.add_argument("--reward-points-milli", type=int, default=5000)

    def handle(self, *args, **options):
        reward_points_milli = int(options["reward_points_milli"] or 0)

        res = award_top_spender_month(reward_points_milli=reward_points_milli)

        if res.created:
            self.stdout.write(self.style.SUCCESS(f"Awarded {res.period_key}: user={res.winner_user_id} total={res.winner_total_cents}"))
        else:
            self.stdout.write(self.style.WARNING(f"Skipped {res.period_key}: reason={res.reason} winner={res.winner_user_id}"))