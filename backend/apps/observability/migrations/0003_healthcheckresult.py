from django.db import migrations, models


class Migration(migrations.Migration):
    initial = False

    dependencies = [("observability", "0002_operational_email_request")]

    operations = [
        migrations.CreateModel(
            name="HealthCheckResult",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("slot", models.DateTimeField(unique=True)),
                ("http_status", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("available", models.BooleanField(default=False)),
                (
                    "database_status",
                    models.CharField(
                        choices=[("up", "Up"), ("down", "Down"), ("unknown", "Unknown")],
                        default="unknown",
                        max_length=7,
                    ),
                ),
                (
                    "cache_status",
                    models.CharField(
                        choices=[("up", "Up"), ("down", "Down"), ("unknown", "Unknown")],
                        default="unknown",
                        max_length=7,
                    ),
                ),
                (
                    "queue_status",
                    models.CharField(
                        choices=[("up", "Up"), ("down", "Down"), ("unknown", "Unknown")],
                        default="unknown",
                        max_length=7,
                    ),
                ),
                ("failure_kind", models.CharField(blank=True, default="")),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={"ordering": ["slot"]},
        ),
    ]
