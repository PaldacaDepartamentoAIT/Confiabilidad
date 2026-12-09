from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0003_alter_maintenance_task_name_choices"),
    ]

    operations = [
        migrations.AlterField(
            model_name="maintenancealert",
            name="task_name",
            field=models.CharField(
                choices=[
                    ("purge_stale_registrations", "Purge stale registrations"),
                    ("purge_stale_password_resets", "Purge stale password resets"),
                    ("purge_expired_sessions", "Purge expired sessions"),
                    ("purge_security_events", "Purge security events"),
                    ("purge_disabled_accounts", "Purge disabled accounts"),
                ],
                db_index=True,
                max_length=64,
            ),
        ),
        migrations.AlterField(
            model_name="maintenancetaskstatus",
            name="task_name",
            field=models.CharField(
                choices=[
                    ("purge_stale_registrations", "Purge stale registrations"),
                    ("purge_stale_password_resets", "Purge stale password resets"),
                    ("purge_expired_sessions", "Purge expired sessions"),
                    ("purge_security_events", "Purge security events"),
                    ("purge_disabled_accounts", "Purge disabled accounts"),
                ],
                max_length=64,
                unique=True,
            ),
        ),
    ]
