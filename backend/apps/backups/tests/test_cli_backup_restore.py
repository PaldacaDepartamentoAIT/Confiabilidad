from io import StringIO
from unittest.mock import patch

import pytest
from django.core.management import CommandError, call_command

from apps.backups.management.commands.db_backup import Command
from apps.backups.services import BackupOperationError
from apps.backups.storage import BackupManifest


def _manifest(backup_id: str = "20261204T090000Z-abc12345") -> BackupManifest:
    return BackupManifest(
        backup_id=backup_id,
        created_at="2026-12-04T09:00:00+00:00",
        size_bytes=512,
        sha256="a" * 64,
        key_id="k1",
        expected_tables=("accounts_user",),
        storage_location=f"/backups/{backup_id}.dump.enc",
    )


def test_db_backup_cli_backup_list_and_restore() -> None:
    m = _manifest()
    out, out_list, out_restore = StringIO(), StringIO(), StringIO()
    with patch("apps.backups.management.commands.db_backup.create_backup", return_value=m):
        call_command(Command(), "backup", stdout=out)
    assert m.backup_id in out.getvalue()

    with patch(
        "apps.backups.management.commands.db_backup.list_external_backups", return_value=[m]
    ):
        call_command(Command(), "list", "--source", "external", stdout=out_list)
    assert m.backup_id in out_list.getvalue() and "k1" in out_list.getvalue()

    with patch("apps.backups.management.commands.db_backup.restore_backup", return_value=m) as rst:
        call_command(
            Command(),
            "restore",
            "--target-database-url",
            "postgres://u:p@db:5432/clean_db",
            "--backup-id",
            m.backup_id,
            stdout=out_restore,
        )
    rst.assert_called_once_with(
        target_db_url="postgres://u:p@db:5432/clean_db",
        backup_id=m.backup_id,
        confirm_target_not_empty=False,
        confirm_production_overwrite=False,
    )
    assert m.backup_id in out_restore.getvalue()


def test_db_backup_cli_wraps_errors_in_command_error() -> None:
    with (
        patch(
            "apps.backups.management.commands.db_backup.restore_backup",
            side_effect=BackupOperationError("Refusing production overwrite."),
        ),
        pytest.raises(CommandError, match="production"),
    ):
        call_command(Command(), "restore", "--target-database-url", "postgres://u:p@db/conf")


@pytest.mark.django_db
def test_db_backup_cli_restore_confirm_flags_and_list_source_all() -> None:
    from django.utils import timezone

    from apps.backups.models import BackupRecord

    m1 = _manifest("20261204T090000Z-ver11111")
    m2 = _manifest("20261204T080000Z-pen22222")
    now = timezone.now()
    BackupRecord.objects.create(
        backup_id=m1.backup_id,
        created_at=now,
        size_bytes=512,
        sha256="a" * 64,
        key_id="k1",
        storage_location=m1.storage_location,
        verification_status=BackupRecord.VerificationStatus.VERIFIED,
        last_verified_at=now,
    )
    out_all = StringIO()
    with patch(
        "apps.backups.management.commands.db_backup.list_external_backups", return_value=[m1, m2]
    ):
        call_command(Command(), "list", "--source", "all", stdout=out_all)
    text = out_all.getvalue()
    assert f"{m1.backup_id} | {m1.created_at} | status=verified" in text
    assert m2.backup_id in text and "Verified backups: 1 / 2" in text

    with patch("apps.backups.management.commands.db_backup.restore_backup", return_value=m1) as rst:
        call_command(
            Command(),
            "restore",
            "--target-database-url",
            "postgres://u:p@db:5432/prod_db",
            "--confirm-target-not-empty",
            "--confirm-production-overwrite",
        )
    rst.assert_called_once_with(
        target_db_url="postgres://u:p@db:5432/prod_db",
        backup_id=None,
        confirm_target_not_empty=True,
        confirm_production_overwrite=True,
    )
