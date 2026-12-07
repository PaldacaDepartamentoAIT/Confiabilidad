import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="BackupAlert",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "condition",
                    models.CharField(
                        choices=[
                            ("backup_execution", "Backup execution"),
                            ("restore_verify_execution", "Restore verification execution"),
                            ("rpo_overdue", "RPO window overdue"),
                            ("restore_verify_overdue", "Restore verification overdue"),
                        ],
                        db_index=True,
                        max_length=32,
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(db_index=True, default=django.utils.timezone.now),
                ),
                ("error_summary", models.CharField(max_length=500)),
                ("resolved_at", models.DateTimeField(blank=True, db_index=True, null=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="BackupExecution",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                (
                    "operation",
                    models.CharField(
                        choices=[
                            ("backup", "Backup"),
                            ("restore_verify", "Restore verification"),
                            ("retention", "Retention cleanup"),
                        ],
                        max_length=32,
                        unique=True,
                    ),
                ),
                ("started_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField()),
                (
                    "status",
                    models.CharField(
                        choices=[("success", "Success"), ("failure", "Failure")],
                        max_length=16,
                    ),
                ),
                ("backup_id", models.CharField(blank=True, default="", max_length=64)),
                ("error_summary", models.CharField(blank=True, default="", max_length=500)),
            ],
            options={"ordering": ["operation"]},
        ),
        migrations.CreateModel(
            name="BackupRecord",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("backup_id", models.CharField(max_length=64, unique=True)),
                ("created_at", models.DateTimeField(db_index=True)),
                ("size_bytes", models.BigIntegerField()),
                ("sha256", models.CharField(max_length=64)),
                ("key_id", models.CharField(max_length=64)),
                ("storage_location", models.CharField(max_length=512)),
                (
                    "verification_status",
                    models.CharField(
                        choices=[
                            ("pending_verification", "Pending verification"),
                            ("verified", "Verified by restore"),
                            ("failed", "Failed"),
                        ],
                        db_index=True,
                        default="pending_verification",
                        max_length=32,
                    ),
                ),
                ("last_verified_at", models.DateTimeField(blank=True, null=True)),
                (
                    "deleted_from_storage_at",
                    models.DateTimeField(blank=True, db_index=True, null=True),
                ),
                ("error_summary", models.CharField(blank=True, default="", max_length=500)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
