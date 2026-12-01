from django.db import migrations, models

_STATUS_CHOICES = [
    ("scheduled", "Scheduled"),
    ("active", "Active"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]


class Migration(migrations.Migration):
    dependencies = [("observability", "0003_healthcheckresult")]

    operations = [
        migrations.CreateModel(
            name="MaintenanceWindow",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("start_at", models.DateTimeField()),
                ("end_at", models.DateTimeField()),
                ("time_zone", models.CharField(max_length=63)),
                (
                    "status",
                    models.CharField(choices=_STATUS_CHOICES, default="scheduled", max_length=10),
                ),
                ("announced_at", models.DateTimeField(blank=True, null=True)),
                ("cancelled_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["start_at"],
                "constraints": [
                    migrations.CheckConstraint(
                        check=models.Q(end_at__gt=models.F("start_at")),
                        name="maintenance_end_after_start",
                    ),
                    migrations.UniqueConstraint(
                        condition=models.Q(status="scheduled"),
                        fields=["status"],
                        name="maintenance_single_scheduled",
                    ),
                ],
            },
        ),
    ]
