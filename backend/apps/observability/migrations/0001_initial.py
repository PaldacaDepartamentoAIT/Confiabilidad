import uuid
from typing import Any

from django.conf import settings
from django.db import migrations, models


def seed_recipients(apps: Any, schema_editor: Any) -> None:
    OperationalRecipient = apps.get_model("observability", "OperationalRecipient")
    emails = getattr(settings, "MAINTENANCE_ALERT_EMAILS", [])
    for email in emails:
        OperationalRecipient.objects.get_or_create(email=email.strip().lower())


def unseed_recipients(apps: Any, schema_editor: Any) -> None:
    OperationalRecipient = apps.get_model("observability", "OperationalRecipient")
    emails = getattr(settings, "MAINTENANCE_ALERT_EMAILS", [])
    if emails:
        OperationalRecipient.objects.filter(
            email__in=[email.strip().lower() for email in emails]
        ).delete()


class Migration(migrations.Migration):
    initial = True

    dependencies: list[tuple[str, str]] = []

    operations: list[migrations.Operation] = [
        migrations.CreateModel(
            name="OperationalRecipient",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("email", models.EmailField(max_length=254, unique=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["email"]},
        ),
        migrations.RunPython(seed_recipients, unseed_recipients),
    ]
