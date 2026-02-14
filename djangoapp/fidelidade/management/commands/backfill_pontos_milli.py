# djangoapp/fidelidade/management/commands/backfill_pontos_milli.py

"""
    Commando para backfill do campo MovimentoPontos.pontos_milli a partir do campo MovimentoPontos.pontos (Decimal 3dp).

    Usage:
        python manage.py backfill_pontos_milli --batch-size 5000 --dry-run --max-batches 10 --start-after-id 0

    Options:
        --batch-size: Tamanho do batch para processar (default: 5000)
        --dry-run: Não fazer alterações no banco de dados (default: False)
        --max-batches: Número máximo de batches para processar (default: 0)
        --start-after-id: ID inicial para começar a processar (default: 0)
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from djangoapp.fidelidade.models.movimento_pontos import MovimentoPontos


def decimal_points_to_milli(value: Decimal) -> int:
    d = Decimal(value).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return int(d * 1000)


class Command(BaseCommand):
    help = "Backfill MovimentoPontos.pontos_milli from legacy MovimentoPontos.pontos (Decimal 3dp)."

    def add_arguments(self, parser):
        parser.add_argument("--batch-size", type=int, default=5000)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument("--max-batches", type=int, default=0)
        parser.add_argument("--start-after-id", type=int, default=0)

    def handle(self, *args: Any, **options: Any):
        batch_size: int = options["batch_size"]
        dry_run: bool = options["dry_run"]
        max_batches: int = options["max_batches"]
        cursor_id: int = options["start_after_id"]

        base_qs = MovimentoPontos.objects.filter(
            pontos_milli__isnull=True,
            pontos__isnull=False,
            id__gt=cursor_id,
        )

        total_remaining = base_qs.count()
        if total_remaining == 0:
            self.stdout.write(self.style.SUCCESS("Nada para backfill."))
            return

        self.stdout.write(
            f"Backfill pontos_milli: {total_remaining} registos "
            f"(batch_size={batch_size}, dry_run={dry_run}, start_after_id={cursor_id})."
        )

        updated_total = 0
        batches = 0
        last_id = None

        while True:
            if max_batches and batches >= max_batches:
                self.stdout.write(self.style.WARNING(f"Parado por max_batches={max_batches}."))
                break

            rows = list(
                MovimentoPontos.objects.filter(
                    pontos_milli__isnull=True,
                    pontos__isnull=False,
                    id__gt=cursor_id,
                )
                .order_by("id")[:batch_size]
                .only("id", "pontos", "pontos_milli")
            )

            if not rows:
                break

            last_id = rows[-1].id
            batches += 1

            for row in rows:
                row.pontos_milli = decimal_points_to_milli(row.pontos)

            if dry_run:
                updated_total += len(rows)
                pct = int((updated_total / total_remaining) * 100) if total_remaining else 100
                self.stdout.write(
                    f"[DRY-RUN] Batch {batches}: {len(rows)} (até id={last_id}) — ~{pct}%."
                )
                cursor_id = last_id
                continue

            with transaction.atomic():
                MovimentoPontos.objects.bulk_update(rows, ["pontos_milli"], batch_size=batch_size)

            updated_total += len(rows)
            pct = int((updated_total / total_remaining) * 100) if total_remaining else 100
            self.stdout.write(
                self.style.SUCCESS(
                    f"Batch {batches}: {len(rows)} (até id={last_id}) — ~{pct}%."
                )
            )

            cursor_id = last_id

        remaining_now = MovimentoPontos.objects.filter(
            pontos_milli__isnull=True,
            pontos__isnull=False,
        ).count()

        self.stdout.write(
            self.style.SUCCESS(f"Concluído. Total actualizado: {updated_total}. Último id: {last_id}.")
        )
        self.stdout.write(self.style.WARNING(f"Ainda por migrar: {remaining_now}."))
        if last_id is not None:
            self.stdout.write(f"Para retomar: usa --start-after-id {last_id}.")