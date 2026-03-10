from django.db import migrations, models


def set_default_kind(apps, schema_editor):
    LoyaltyPlan = apps.get_model("fidelidade", "LoyaltyPlan")
    LoyaltyPlan.objects.filter(code="DEFAULT").update(kind="default")


class Migration(migrations.Migration):
    dependencies = [
        ("fidelidade", "0037_seed_loyalty_default"),
    ]

    operations = [
        migrations.AddField(
            model_name="loyaltyplan",
            name="kind",
            field=models.CharField(
                choices=[
                    ("default", "Default"),
                    ("student", "Student"),
                    ("partner", "Partner"),
                    ("custom", "Custom"),
                ],
                default="custom",
                max_length=16,
                db_index=True,
                help_text="Plan category used for default validity rules (e.g., student until 31/08).",
            ),
        ),
        migrations.RunPython(set_default_kind, migrations.RunPython.noop),
    ]