# djangoapp/fidelidade/migrations/0037_seed_loyalty_default.py
from __future__ import annotations

from django.db import migrations


def seed_loyalty_default(apps, schema_editor):
    LoyaltyPolicy = apps.get_model("fidelidade", "LoyaltyPolicy")
    LoyaltyPlan = apps.get_model("fidelidade", "LoyaltyPlan")

    full_time_policy, _ = LoyaltyPolicy.objects.get_or_create(
        code="FULL_TIME_STANDARD",
        defaults={
            "title": "Standard (full time)",
            "cashback_rate_milli": 70,  # 7.0%
            "xp_multiplier_milli": 1000,
            "is_active": True,
        },
    )

    LoyaltyPlan.objects.get_or_create(
        code="DEFAULT",
        defaults={
            "title": "Default",
            "kind": "Default",
            "priority": 0,
            "window": None,
            "primary_policy": full_time_policy,
            "fallback_policy": full_time_policy,
            "is_active": True,
        },
    )


class Migration(migrations.Migration):
    dependencies = [
        ("fidelidade", "0036_loyaltypolicy_timewindow_loyaltyplan_userentitlement"),
    ]

    operations = [
        migrations.RunPython(seed_loyalty_default, migrations.RunPython.noop),
    ]