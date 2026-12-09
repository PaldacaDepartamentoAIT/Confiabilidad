import base64
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.backups.crypto import BackupKeyRing
from apps.backups.management.commands.db_backup import Command
from apps.backups.models import BackupRecord
from apps.backups.services import BackupOperationError, create_backup, run_restore_verification
from apps.backups.storage import FilesystemBackupStorage

pytestmark = pytest.mark.django_db


def _ring() -> BackupKeyRing:
    return BackupKeyRing.from_config("k1:" + base64.b64encode(b"\x03" * 32).decode("ascii"), [])


def _seed_backup(storage: FilesystemBackupStorage, payload: bytes, tables: tuple[str, ...]) -> str:
    with (
        patch("apps.backups.services.list_public_tables", return_value=tables),
        patch(
            "apps.backups.services.run_pg_dump", side_effect=lambda _u, p: p.write_bytes(payload)
        ),
    ):
        m = create_backup(
            storage=storage,
            key_ring=_ring(),
            db_url="postgres://u:p@db:5432/prod_db",
            use_lock=False,
            apply_retention_policy=False,
        )
    return m.backup_id


def test_run_restore_verification_verifies_and_cleans_temp_db(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "ext")
    bid = _seed_backup(storage, b"GOOD-DUMP", ("accounts_user", "core_demorecord"))
    dropped: list[str] = []

    with (
        patch(
            "apps.backups.services._create_temp_database",
            return_value="postgres://u:p@db:5432/tmp_v1",
        ),
        patch(
            "apps.backups.services._drop_temp_database",
            side_effect=lambda _u, name: dropped.append(name),
        ),
        patch(
            "apps.backups.services.list_public_tables",
            side_effect=[(), ("accounts_user", "core_demorecord")],
        ),
        patch("apps.backups.services.run_pg_restore"),
        patch("apps.backups.services._check_restored_integrity") as mock_check,
    ):
        verified = run_restore_verification(
            storage=storage,
            key_ring=_ring(),
            test_server_url="postgres://u:p@db:5432/prod_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
        )

    assert verified.backup_id == bid
    mock_check.assert_called_once()
    assert len(dropped) == 1
    rec = BackupRecord.objects.get(backup_id=bid)
    assert rec.verification_status == BackupRecord.VerificationStatus.VERIFIED
    assert rec.last_verified_at is not None


def test_run_restore_verification_falls_back_to_older_backup_when_newest_fails(
    tmp_path: Path,
) -> None:
    storage = FilesystemBackupStorage(tmp_path / "ext")
    old_id = _seed_backup(storage, b"OLD-GOOD", ("core_demorecord",))
    new_id = _seed_backup(storage, b"NEW-CORRUPT", ("core_demorecord",))
    # Forzar orden determinista: new_id más reciente que old_id.
    BackupRecord.objects.filter(backup_id=old_id).update(
        created_at=timezone.now() - timedelta(hours=1)
    )
    (tmp_path / "ext" / f"{new_id}.dump.enc").write_bytes(b"corrupted")

    dropped: list[str] = []
    with (
        patch(
            "apps.backups.services._create_temp_database",
            return_value="postgres://u:p@db:5432/tmp_v2",
        ),
        patch(
            "apps.backups.services._drop_temp_database", side_effect=lambda _u, n: dropped.append(n)
        ),
        patch(
            "apps.backups.services.list_public_tables",
            side_effect=[(), (), ("core_demorecord",)],
        ),
        patch("apps.backups.services.run_pg_restore"),
        patch("apps.backups.services._check_restored_integrity"),
    ):
        # La prueba falla en new_id (sha256 inválido) y valida old_id automáticamente.
        with patch.object(storage, "list_manifests") as mock_list:
            real_manifests = FilesystemBackupStorage(tmp_path / "ext").list_manifests()
            ordered = sorted(real_manifests, key=lambda x: x.backup_id == new_id, reverse=True)
            mock_list.return_value = ordered
            verified = run_restore_verification(
                storage=storage,
                key_ring=_ring(),
                test_server_url="postgres://u:p@db:5432/prod_db",
                production_db_url="postgres://u:p@db:5432/prod_db",
            )

    assert verified.backup_id == old_id
    assert len(dropped) == 2
    assert (
        BackupRecord.objects.get(backup_id=new_id).verification_status
        == BackupRecord.VerificationStatus.FAILED
    )
    assert (
        BackupRecord.objects.get(backup_id=old_id).verification_status
        == BackupRecord.VerificationStatus.VERIFIED
    )


def test_run_restore_verification_raises_when_all_fail_and_cli_list_distinguishes_status(
    tmp_path: Path,
) -> None:
    storage = FilesystemBackupStorage(tmp_path / "ext")
    with pytest.raises(BackupOperationError):
        run_restore_verification(storage=storage, key_ring=_ring())

    now = timezone.now()
    BackupRecord.objects.create(
        backup_id="bkp-ver",
        created_at=now,
        size_bytes=10,
        sha256="a" * 64,
        key_id="k1",
        storage_location="/a",
        verification_status=BackupRecord.VerificationStatus.VERIFIED,
        last_verified_at=now,
    )
    BackupRecord.objects.create(
        backup_id="bkp-pend",
        created_at=now,
        size_bytes=10,
        sha256="b" * 64,
        key_id="k1",
        storage_location="/b",
        verification_status=BackupRecord.VerificationStatus.PENDING_VERIFICATION,
    )

    out_list = StringIO()
    call_command(Command(), "list", "--source", "db", stdout=out_list)
    text = out_list.getvalue()
    assert "bkp-ver" in text and "verified" in text
    assert "bkp-pend" in text and "pending_verification" in text
    assert "Verified backups: 1 / 2" in text

    out_verify = StringIO()
    fake_m = MagicMock(backup_id="bkp-ver", key_id="k1")
    with patch(
        "apps.backups.management.commands.db_backup.run_restore_verification", return_value=fake_m
    ):
        call_command(Command(), "verify-restore", stdout=out_verify)
    assert "bkp-ver" in out_verify.getvalue()


def test_run_restore_verification_all_candidates_fail_and_integrity_checks(tmp_path: Path) -> None:
    from apps.backups.services import _check_restored_integrity

    storage = FilesystemBackupStorage(tmp_path / "ext")
    bad_id = _seed_backup(storage, b"BAD-DUMP", ("accounts_user",))
    with (
        patch("apps.backups.services._create_temp_database", return_value="postgres://u:p@db/tmp"),
        patch("apps.backups.services._drop_temp_database"),
        patch("apps.backups.services.list_public_tables", return_value=()),
        patch("apps.backups.services.run_pg_restore", side_effect=RuntimeError("corrupt dump")),
        pytest.raises(BackupOperationError, match="failed for all candidate backups"),
    ):
        run_restore_verification(
            storage=storage,
            key_ring=_ring(),
            test_server_url="postgres://u:p@db:5432/prod_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
        )
    assert (
        BackupRecord.objects.get(backup_id=bad_id).verification_status
        == BackupRecord.VerificationStatus.FAILED
    )

    with (
        patch("apps.backups.services.list_public_tables", return_value=("accounts_user",)),
        pytest.raises(BackupOperationError, match="missing tables: core_demorecord"),
    ):
        _check_restored_integrity("postgres://u:p@db/tmp", ("accounts_user", "core_demorecord"))

    fake_cur = MagicMock()
    fake_cur.fetchall.return_value = [("fk_broken",)]
    fake_conn = MagicMock()
    fake_conn.__enter__.return_value = fake_conn
    fake_conn.cursor.return_value.__enter__.return_value = fake_cur
    with (
        patch("apps.backups.services.list_public_tables", return_value=("accounts_user",)),
        patch("apps.backups.services.psycopg.connect", return_value=fake_conn),
        pytest.raises(BackupOperationError, match="unvalidated constraints: fk_broken"),
    ):
        _check_restored_integrity("postgres://u:p@db/tmp", ("accounts_user",))

    fake_cur.fetchall.return_value = []
    with (
        patch("apps.backups.services.list_public_tables", return_value=("accounts_user",)),
        patch("apps.backups.services.psycopg.connect", return_value=fake_conn),
    ):
        _check_restored_integrity("postgres://u:p@db/tmp", ("accounts_user",))
    assert any("SELECT EXISTS" in str(c.args[0]) for c in fake_cur.execute.call_args_list)
