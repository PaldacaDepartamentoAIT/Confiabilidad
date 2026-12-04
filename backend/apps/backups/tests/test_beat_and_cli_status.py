from io import StringIO
from unittest.mock import MagicMock, patch

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django_celery_beat.models import PeriodicTask
from django_celery_beat.schedulers import DatabaseScheduler

from config.celery import app as celery_app


def test_celery_beat_schedule_includes_backup_tasks() -> None:
    schedule = settings.CELERY_BEAT_SCHEDULE
    assert schedule["backups-run-automatic"] == {
        "task": "apps.backups.tasks.run_scheduled_backup",
        "schedule": settings.BACKUP_SCHEDULE_INTERVAL_SECONDS,
    }
    assert schedule["backups-run-restore-verify"] == {
        "task": "apps.backups.tasks.run_scheduled_restore_verification",
        "schedule": settings.BACKUP_RESTORE_TEST_INTERVAL_SECONDS,
    }
    assert schedule["backups-check-overdue-windows"] == {
        "task": "apps.backups.tasks.check_backup_windows",
        "schedule": settings.BACKUP_WINDOW_CHECK_INTERVAL_SECONDS,
    }


@pytest.mark.django_db(transaction=True)
def test_database_scheduler_syncs_backup_periodic_tasks() -> None:
    scheduler = DatabaseScheduler(app=celery_app)
    try:
        expected = {
            "backups-run-automatic": (
                "apps.backups.tasks.run_scheduled_backup",
                settings.BACKUP_SCHEDULE_INTERVAL_SECONDS,
            ),
            "backups-run-restore-verify": (
                "apps.backups.tasks.run_scheduled_restore_verification",
                settings.BACKUP_RESTORE_TEST_INTERVAL_SECONDS,
            ),
            "backups-check-overdue-windows": (
                "apps.backups.tasks.check_backup_windows",
                settings.BACKUP_WINDOW_CHECK_INTERVAL_SECONDS,
            ),
        }
        for name, (task_path, every_seconds) in expected.items():
            periodic = PeriodicTask.objects.get(name=name)
            assert periodic.enabled is True
            assert periodic.task == task_path
            assert periodic.interval is not None
            assert periodic.interval.every == every_seconds
    finally:
        scheduler.close()


@pytest.mark.django_db
def test_cli_async_enqueues_celery_tasks_and_reports_status() -> None:
    out_bkp = StringIO()
    with (
        patch(
            "apps.backups.tasks.run_scheduled_backup.delay",
            return_value=MagicMock(id="task-bkp-1"),
        ) as mock_bkp_delay,
        patch("apps.backups.management.commands.db_backup.create_backup") as mock_sync_bkp,
    ):
        call_command("db_backup", "backup", "--async", stdout=out_bkp)
    mock_bkp_delay.assert_called_once_with()
    mock_sync_bkp.assert_not_called()
    assert "task-bkp-1" in out_bkp.getvalue()

    out_ver = StringIO()
    with (
        patch(
            "apps.backups.tasks.run_scheduled_restore_verification.delay",
            return_value=MagicMock(id="task-ver-1"),
        ) as mock_ver_delay,
        patch(
            "apps.backups.management.commands.db_backup.run_restore_verification"
        ) as mock_sync_ver,
    ):
        call_command("db_backup", "verify-restore", "--async", stdout=out_ver)
    mock_ver_delay.assert_called_once_with()
    mock_sync_ver.assert_not_called()
    assert "task-ver-1" in out_ver.getvalue()

    with pytest.raises(CommandError, match="--async"):
        call_command("db_backup", "verify-restore", "--async", "--backup-id", "bkp-1")

    out_status = StringIO()
    call_command("db_backup", "status", stdout=out_status)
    assert "Verified backups:" in out_status.getvalue()
