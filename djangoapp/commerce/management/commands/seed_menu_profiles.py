# djangoapp/commerce/management/commands/seed_menu_profiles.py
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from djangoapp.commerce.models.menu import MenuProfile


class Command(BaseCommand):
    help = "Seed default and student MenuProfiles (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        created = 0
        updated = 0

        seeds = [
            {"slug": "default", "name": "Default", "is_active": True},
            {"slug": "student", "name": "Student", "is_active": True},
        ]

        for s in seeds:
            obj, was_created = MenuProfile.objects.get_or_create(
                slug=s["slug"],
                defaults={"name": s["name"], "is_active": s["is_active"]},
            )
            if was_created:
                created += 1
                continue

            changed = False
            if obj.name != s["name"]:
                obj.name = s["name"]
                changed = True
            if obj.is_active != s["is_active"]:
                obj.is_active = s["is_active"]
                changed = True

            if changed:
                obj.save(update_fields=["name", "is_active", "updated_at"])
                updated += 1

        self.stdout.write(self.style.SUCCESS(f"Done. created={created} updated={updated}"))