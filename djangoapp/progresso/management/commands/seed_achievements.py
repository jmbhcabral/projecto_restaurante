# djangoapp/progresso/management/commands/seed_achievements.py
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from djangoapp.progresso.models.achievement_level import AchievementLevel
from djangoapp.progresso.models.progress_reward import ProgressReward

CATALOG = [
    # ----------------------------
    # Daily
    # ----------------------------
    {
        "code": "daily_1_purchase",
        "order": 10,
        "title": "Compra do dia",
        "description": "Faz 1 compra elegível no dia.",
        "rule": {
            "type": "purchase_count",
            "min": 1,
            "window": {"kind": "day"},
            "repeat": {"kind": "day"},
        },
        "meta": {
            "badge": "badge_daily_1_purchase",
            "group": "daily",
            "difficulty": "normal",
            "rarity": "common",
            "icon": "CalendarCheck",
            "color": "green",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": None,
    },
    {
        "code": "daily_lunch_and_dinner",
        "order": 11,
        "title": "Um dia em cheio",
        "description": "Faz uma compra ao almoço e outra ao jantar no mesmo dia (1x por mês).",
        "rule": {
            "type": "lunch_and_dinner_same_day",
            "window": {"kind": "day"},
            "repeat": {"kind": "month"},
            "lunch_start": "11:00",
            "lunch_end": "15:59",
            "dinner_start": "18:00",
            "dinner_end": "22:59",
        },
        "meta": {
            "badge": "badge_daily_full_day",
            "group": "daily",
            "difficulty": "hard",
            "rarity": "rare",
            "icon": "SunMoon",
            "color": "purple",
            "xp_bonus": 0,
            "ui": {"show_progress": True, "highlight": True},
        },
        "reward": {
            "event_code": "ACH:daily_lunch_and_dinner",
            "points_milli": 1000,
        },
    },

    # ----------------------------
    # Weekly
    # ----------------------------
    {
        "code": "weekly_2_distinct_days",
        "order": 20,
        "title": "2 dias na semana",
        "description": "Faz compras em 2 dias diferentes na semana.",
        "rule": {
            "type": "distinct_purchase_days",
            "min_days": 2,
            "window": {"kind": "week"},
            "repeat": {"kind": "week"},
        },
        "meta": {
            "badge": "badge_weekly_2_days",
            "group": "weekly",
            "difficulty": "normal",
            "rarity": "common",
            "icon": "CalendarDays",
            "color": "blue",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": {
            "event_code": "ACH:weekly_2_distinct_days",
            "points_milli": 300,
        },
    },
    {
        "code": "weekly_3_distinct_days",
        "order": 21,
        "title": "3 dias na semana",
        "description": "Faz compras em 3 dias diferentes na semana.",
        "rule": {
            "type": "distinct_purchase_days",
            "min_days": 3,
            "window": {"kind": "week"},
            "repeat": {"kind": "week"},
        },
        "meta": {
            "badge": "badge_weekly_3_days",
            "group": "weekly",
            "difficulty": "normal",
            "rarity": "common",
            "icon": "Receipt",
            "color": "blue",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": {
            "event_code": "ACH:weekly_3_distinct_days",
            "points_milli": 500,
        },
    },
    {
        "code": "weekly_5_distinct_days_hard",
        "order": 22,
        "title": "Semana em cheio",
        "description": "Faz compras em 5 dias diferentes na semana.",
        "rule": {
            "type": "distinct_purchase_days",
            "min_days": 5,
            "window": {"kind": "week"},
            "repeat": {"kind": "week"},
        },
        "meta": {
            "badge": "badge_weekly_5_days",
            "group": "weekly",
            "difficulty": "hard",
            "rarity": "epic",
            "icon": "Flame",
            "color": "red",
            "xp_bonus": 0,
            "ui": {"show_progress": True, "highlight": True},
        },
        "reward": {
            "event_code": "ACH:weekly_5_distinct_days_hard",
            "points_milli": 1000,
        },
    },

    # ----------------------------
    # Monthly
    # ----------------------------
    {
        "code": "monthly_8_distinct_days",
        "order": 30,
        "title": "8 dias no mês",
        "description": "Faz compras em 8 dias diferentes no mês.",
        "rule": {
            "type": "distinct_purchase_days",
            "min_days": 8,
            "window": {"kind": "month"},
            "repeat": {"kind": "month"},
        },
        "meta": {
            "badge": "badge_monthly_8_days",
            "group": "monthly",
            "difficulty": "normal",
            "rarity": "rare",
            "icon": "CalendarRange",
            "color": "purple",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": {
            "event_code": "ACH:monthly_8_distinct_days",
            "points_milli": 1000,
        },
    },
    {
        "code": "monthly_15_distinct_days",
        "order": 31,
        "title": "Mês em cheio",
        "description": "Faz compras em 15 dias diferentes no mês.",
        "rule": {
            "type": "distinct_purchase_days",
            "min_days": 15,
            "window": {"kind": "month"},
            "repeat": {"kind": "month"},
        },
        "meta": {
            "badge": "badge_monthly_15_days",
            "group": "monthly",
            "difficulty": "hard",
            "rarity": "epic",
            "icon": "Sparkles",
            "color": "gold",
            "xp_bonus": 0,
            "ui": {"show_progress": True, "highlight": True},
        },
        "reward": {
            "event_code": "ACH:monthly_15_distinct_days",
            "points_milli": 2000,
        },
    },
    {
        "code": "monthly_spend_200",
        "order": 32,
        "title": "Gasto mensal 200€",
        "description": "Acumula 200€ em compras elegíveis no mês.",
        "rule": {
            "type": "lifetime_spend_cents",
            "min_cents": 20000,
            "window": {"kind": "month"},
            "repeat": {"kind": "month"},
        },
        "meta": {
            "badge": "badge_monthly_spend_200",
            "group": "monthly",
            "difficulty": "hard",
            "rarity": "rare",
            "icon": "Wallet",
            "color": "purple",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": {
            "event_code": "ACH:monthly_spend_200",
            "points_milli": 2000,
        },
    },

    # ----------------------------
    # Yearly
    # ----------------------------
    {
        "code": "yearly_12_purchases",
        "order": 40,
        "title": "12 compras no ano",
        "description": "Faz 12 compras elegíveis no ano civil.",
        "rule": {
            "type": "purchase_count",
            "min": 12,
            "window": {"kind": "year"},
            "repeat": {"kind": "year"},
        },
        "meta": {
            "badge": "badge_yearly_12",
            "group": "yearly",
            "difficulty": "normal",
            "rarity": "rare",
            "icon": "Trophy",
            "color": "gold",
            "xp_bonus": 0,
            "ui": {"show_progress": True},
        },
        "reward": {
            "event_code": "ACH:yearly_12_purchases",
            "points_milli": 3000,
        },
    },
    {
        "code": "yearly_24_purchases",
        "order": 41,
        "title": "24 compras no ano",
        "description": "Faz 24 compras elegíveis no ano civil.",
        "rule": {
            "type": "purchase_count",
            "min": 24,
            "window": {"kind": "year"},
            "repeat": {"kind": "year"},
        },
        "meta": {
            "badge": "badge_yearly_24",
            "group": "yearly",
            "difficulty": "hard",
            "rarity": "epic",
            "icon": "Medal",
            "color": "gold",
            "xp_bonus": 0,
            "ui": {"show_progress": True, "highlight": True},
        },
        "reward": {
            "event_code": "ACH:yearly_24_purchases",
            "points_milli": 6000,
        },
    },
    {
        "code": "yearly_spend_700",
        "order": 42,
        "title": "Gasto anual 700€",
        "description": "Acumula 700€ em compras elegíveis no ano civil.",
        "rule": {
            "type": "lifetime_spend_cents",
            "min_cents": 70000,
            "window": {"kind": "year"},
            "repeat": {"kind": "year"},
        },
        "meta": {
            "badge": "badge_yearly_spend_700",
            "group": "yearly",
            "difficulty": "hard",
            "rarity": "legendary",
            "icon": "Crown",
            "color": "gold",
            "xp_bonus": 0,
            "ui": {"show_progress": True, "highlight": True},
        },
        "reward": {
            "event_code": "ACH:yearly_spend_700",
            "points_milli": 7500,
        },
    },
]


class Command(BaseCommand):
    help = "Seed/Update progress achievements and rewards."

    @transaction.atomic
    def handle(self, *args, **options):
        levels_created = 0
        levels_updated = 0
        rewards_created = 0
        rewards_updated = 0
        rewards_disabled = 0

        for item in CATALOG:
            lvl, created = AchievementLevel.objects.update_or_create(
                code=item["code"],
                defaults={
                    "order": item["order"],
                    "title": item["title"],
                    "description": item.get("description", ""),
                    "is_active": True,
                    "rule": item.get("rule", {}),
                    "meta": item.get("meta", {}),
                    "starts_at": None,
                    "ends_at": None,
                },
            )

            if created:
                levels_created += 1
            else:
                levels_updated += 1

            reward_cfg = item.get("reward")

            if reward_cfg:
                _, r_created = ProgressReward.objects.update_or_create(
                    level=lvl,
                    defaults={
                        "is_active": True,
                        "event_code": reward_cfg["event_code"],
                        "reward_type": ProgressReward.RewardType.POINTS,
                        "points_milli": int(reward_cfg["points_milli"]),
                        "meta": {},
                    },
                )
                if r_created:
                    rewards_created += 1
                else:
                    rewards_updated += 1
            else:
                # Disable existing reward if seed says none.
                try:
                    r = lvl.reward
                except ProgressReward.DoesNotExist:
                    r = None

                if r and r.is_active:
                    r.is_active = False
                    r.save(update_fields=["is_active", "updated_at"])
                    rewards_disabled += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Seed complete: "
                f"levels_created={levels_created}, levels_updated={levels_updated}, "
                f"rewards_created={rewards_created}, rewards_updated={rewards_updated}, "
                f"rewards_disabled={rewards_disabled}"
            )
        )