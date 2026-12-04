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
