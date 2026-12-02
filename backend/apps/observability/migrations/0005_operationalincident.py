import uuid

from django.db import migrations, models

_STATE_CHOICES = [
    ("pending", "Pending"),
    ("open", "Open"),
    ("closed", "Closed"),
]
_CATEGORY_CHOICES = [("dependency", "Dependency"), ("metric", "Metric")]


class Migration(migrations.Migration):
    dependencies = [("observability", "0004_maintenancewindow")]

    operations = [
        migrations.CreateModel(
            name="OperationalIncident",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("incident_key", models.CharField(max_length=30)),
                (
                    "category",
                    models.CharField(choices=_CATEGORY_CHOICES, max_length=11),
                ),
                (
                    "state",
                    models.CharField(choices=_STATE_CHOICES, default="pending", max_length=8),
                ),
                ("opened_at", models.DateTimeField(blank=True, null=True)),
                ("closed_at", models.DateTimeField(blank=True, null=True)),
                ("breach_streak", models.PositiveIntegerField(default=0)),
                ("healthy_streak", models.PositiveIntegerField(default=0)),
                ("last_value", models.JSONField(blank=True, null=True)),
                ("alerted_at", models.DateTimeField(blank=True, null=True)),
                ("recovery_notified_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "ordering": ["-created_at"],
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(state="open"),
                        fields=["incident_key"],
                        name="incident_single_open_per_key",
                    ),
                ],
            },
        ),
    ]
