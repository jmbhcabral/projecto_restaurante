# djangoapp/fidelidade/migrations/0042_uniq_purchase_qr_code_global.py
from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("fidelidade", "0041_seed_default_ementa_fidelidade"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="movimentopontos",
            constraint=models.UniqueConstraint(
                condition=models.Q(code__startswith="PURCHASE:QR:"),
                fields=["code"],
                name="uniq_purchase_qr_code_global",
            ),
        ),
    ]
