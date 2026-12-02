import uuid

from django.db import migrations, models

_ORIGIN_CHOICES = [
    ("account", "Account"),
    ("purge", "Purge"),
    ("alert", "Alert"),
    ("recovery", "Recovery"),
    ("maintenance", "Maintenance"),
]


class Migration(migrations.Migration):
    dependencies = [("observability", "0005_operationalincident")]

    operations = [
        migrations.CreateModel(
            name="EmailFailureEvent",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("failed_at", models.DateTimeField(auto_now_add=True)),
                ("origin", models.CharField(choices=_ORIGIN_CHOICES, max_length=11)),
                ("error_type", models.CharField(max_length=63)),
            ],
            options={
                "ordering": ["-failed_at"],
                "indexes": [
                    models.Index(fields=["failed_at"], name="email_failure_failed_at"),
                ],
            },
        ),
    ]
