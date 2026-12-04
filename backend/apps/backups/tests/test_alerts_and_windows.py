import base64
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.backups.alerts import (
    check_overdue_windows,
    record_operation_failure,
    record_operation_success,
    sanitize_error,
)
from apps.backups.management.commands.db_backup import Command
from apps.backups.models import BackupAlert, BackupExecution, BackupRecord
from apps.backups.services import BackupOperationError, create_backup, run_restore_verification
from apps.backups.storage import FilesystemBackupStorage

pytestmark = pytest.mark.django_db


def test_sanitize_error_redacts_database_passwords() -> None:
    summary = sanitize_error(RuntimeError("connect postgres://conf:supersecret@db:5432/p failed"))
    assert "supersecret" not in summary and "postgres://conf:***@" in summary


def test_consecutive_failures_suppress_duplicate_emails_and_success_resolves(
    caplog: pytest.LogCaptureFixture,
) -> None:
    op, cond = BackupExecution.Operation.BACKUP, BackupAlert.Condition.BACKUP_EXECUTION
    with override_settings(BACKUP_ALERT_EMAILS=["ops@example.com"]):
        now = timezone.now()
        with caplog.at_level("ERROR"):
            for msg in ("first failure", "second failure"):
                record_operation_failure(
                    operation=op, condition=cond, started_at=now, exc=RuntimeError(msg)
                )
        assert BackupAlert.objects.filter(condition=cond, resolved_at__isnull=True).count() == 2
        assert len(mail.outbox) == 1 and "first failure" in mail.outbox[0].body
        assert BackupExecution.objects.get(operation=op).status == "failure"
        record_operation_success(operation=op, condition=cond, started_at=now, backup_id="bkp-ok")
        assert BackupAlert.objects.filter(condition=cond, resolved_at__isnull=True).count() == 0


def test_db_outage_while_recording_failure_logs_and_skips_email(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with (
        override_settings(BACKUP_ALERT_EMAILS=["ops@example.com"]),
        patch(
            "apps.backups.alerts.BackupAlert.objects.filter", side_effect=RuntimeError("db down")
        ),
        caplog.at_level("ERROR"),
    ):
        record_operation_failure(
            operation=BackupExecution.Operation.BACKUP,
            condition=BackupAlert.Condition.BACKUP_EXECUTION,
            started_at=timezone.now(),
            exc=RuntimeError("backup crash"),
        )
    assert len(mail.outbox) == 0 and "Failed to persist backup failure state" in caplog.text


def test_check_overdue_windows_opens_and_resolves_alerts_with_grace() -> None:
    with override_settings(
        BACKUP_ALERT_EMAILS=["ops@example.com"],
        BACKUP_SCHEDULE_INTERVAL_SECONDS=3600.0,
        BACKUP_RPO_GRACE_SECONDS=600,
        BACKUP_RESTORE_TEST_INTERVAL_SECONDS=7200.0,
        BACKUP_RESTORE_TEST_GRACE_SECONDS=600,
    ):
        now = timezone.now()
        BackupExecution.objects.create(
            operation=BackupExecution.Operation.BACKUP,
            started_at=now - timedelta(seconds=5000),
            finished_at=now - timedelta(seconds=5000),
            status=BackupExecution.Status.SUCCESS,
            backup_id="old-bkp",
        )
        assert check_overdue_windows(now=now) == {
            "rpo_overdue": True,
            "restore_verify_overdue": True,
        }
        assert len(mail.outbox) == 2

        BackupExecution.objects.filter(operation=BackupExecution.Operation.BACKUP).update(
            finished_at=now - timedelta(seconds=100)
        )
        BackupRecord.objects.create(
            backup_id="old-bkp",
            created_at=now - timedelta(seconds=100),
            size_bytes=10,
            sha256="a" * 64,
            key_id="k1",
            storage_location="/a",
            verification_status=BackupRecord.VerificationStatus.VERIFIED,
            last_verified_at=now - timedelta(seconds=100),
        )
        assert check_overdue_windows(now=now) == {
            "rpo_overdue": False,
            "restore_verify_overdue": False,
        }
        assert BackupAlert.objects.filter(resolved_at__isnull=True).count() == 0


def test_services_record_failures_and_cli_status_check_windows(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "ext")
    test_key = "k1:" + base64.b64encode(b"\x01" * 32).decode("ascii")
    with (
        override_settings(BACKUP_ENCRYPTION_ACTIVE_KEY=test_key),
        patch("apps.backups.services.list_public_tables", return_value=()),
        patch("apps.backups.services.run_pg_dump", side_effect=RuntimeError("pg_dump error")),
        pytest.raises(RuntimeError, match="pg_dump error"),
    ):
        create_backup(
            storage=storage,
            db_url="postgres://u:p@db:5432/prod_db",
            use_lock=False,
            apply_retention_policy=False,
        )
    assert BackupExecution.objects.get(operation="backup").status == "failure"
    with (
        override_settings(BACKUP_ENCRYPTION_ACTIVE_KEY=test_key),
        pytest.raises(BackupOperationError),
    ):
        run_restore_verification(storage=storage)
    assert BackupExecution.objects.get(operation="restore_verify").status == "failure"

    out_status, out_win = StringIO(), StringIO()
    call_command(Command(), "status", stdout=out_status)
    assert "backup: failure" in out_status.getvalue()
    call_command(Command(), "check-windows", stdout=out_win)
    assert "RPO overdue:" in out_win.getvalue()
