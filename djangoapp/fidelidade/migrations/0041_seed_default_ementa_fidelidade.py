# djangoapp/fidelidade/migrations/0041_seed_default_ementa_fidelidade.py
from __future__ import annotations

from django.db import migrations

DEFAULT_EMENTA_NAME = "DEFAULT"
DEFAULT_FIDELIDADE_NAME = "DEFAULT"


def seed_defaults(apps, schema_editor):
    # English comment: Use historical models (apps.get_model) to stay migration-safe.
    Ementa = apps.get_model("restau", "Ementa")
    Fidelidade = apps.get_model("fidelidade", "Fidelidade")

    ementa_default, _ = Ementa.objects.get_or_create(
        nome=DEFAULT_EMENTA_NAME,
        defaults={
            "descricao": "System default (auto-created)",
            "nome_campo_preco_selecionado": "preco_1",
        },
    )

    Fidelidade.objects.get_or_create(
        nome=DEFAULT_FIDELIDADE_NAME,
        defaults={
            "desconto": 0,
            "ementa": ementa_default,
        },
    )


def unseed_defaults(apps, schema_editor):
    # English comment: Intentionally no-op to avoid deleting production data on rollback.
    return


class Migration(migrations.Migration):
    dependencies = [
        ("restau", "0059_alter_products_preco_1_alter_products_preco_2_and_more"),
        ("fidelidade", "0040_movimentopontos_applied_policy_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_defaults, unseed_defaults),
    ]