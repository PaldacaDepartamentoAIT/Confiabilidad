from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.backups.management.commands.db_backup import Command
from apps.backups.models import BackupAlert, BackupExecution, BackupRecord
from apps.backups.retention import (
    apply_retention,
    backup_and_retention_lock,
    select_retained_backup_ids,
)
from apps.backups.storage import BackupManifest, FilesystemBackupStorage

pytestmark = pytest.mark.django_db


def _m(bid: str, ts: str) -> BackupManifest:
    return BackupManifest(bid, ts, 128, "a" * 64, "k1", ("core_demorecord",), f"/b/{bid}.enc")


def test_backup_models_and_migrations_clean() -> None:
    call_command("makemigrations", "backups", check=True, dry_run=True, stdout=StringIO())
    now = timezone.now()
    rec = BackupRecord.objects.create(
        backup_id="bkp-1",
        created_at=now,
        size_bytes=100,
        sha256="b" * 64,
        key_id="k1",
        storage_location="/b/1",
    )
    assert not rec.is_verified
    assert BackupAlert.objects.create(
        condition=BackupAlert.Condition.BACKUP_EXECUTION, error_summary="e"
    ).is_open
    assert (
        BackupExecution.objects.create(
            operation=BackupExecution.Operation.BACKUP,
            started_at=now,
            finished_at=now,
            status="success",
        ).status
        == BackupExecution.Status.SUCCESS
    )


def test_select_retained_backup_ids_applies_gfs_and_protects_latest_verified() -> None:
    manifests = [
        _m("d-fail", "2026-11-30T10:00:00+00:00"),
        _m("d-4", "2026-11-29T10:00:00+00:00"),
        _m("d-3", "2026-11-28T10:00:00+00:00"),
        _m("d-2-wk", "2026-11-21T10:00:00+00:00"),
        _m("d-1-ver", "2026-10-15T10:00:00+00:00"),
        _m("d-0-old", "2026-08-01T10:00:00+00:00"),
    ]
    kept = select_retained_backup_ids(
        manifests, verified_ids={"d-1-ver"}, failed_ids={"d-fail"}, daily=2, weekly=1, monthly=1
    )
    assert {"d-4", "d-3", "d-1-ver"} <= kept
    assert "d-fail" not in kept and "d-0-old" not in kept


def test_apply_retention_deletes_expired_and_marks_deleted_in_db(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "ext")
    for bid, ts, st in [
        ("bkp-new", "2026-11-30T10:00:00+00:00", BackupRecord.VerificationStatus.VERIFIED),
        (
            "bkp-mid",
            "2026-11-29T10:00:00+00:00",
            BackupRecord.VerificationStatus.PENDING_VERIFICATION,
        ),
        (
            "bkp-old",
            "2026-09-01T10:00:00+00:00",
            BackupRecord.VerificationStatus.PENDING_VERIFICATION,
        ),
    ]:
        enc = tmp_path / f"{bid}.enc"
        enc.write_bytes(b"cipher")
        s = storage.upload_backup(enc, _m(bid, ts))
        BackupRecord.objects.create(
            backup_id=bid,
            created_at=ts,
            size_bytes=s.size_bytes,
            sha256=s.sha256,
            key_id="k1",
            storage_location=s.storage_location,
            verification_status=st,
        )

    fake_lock = MagicMock()
    fake_client = MagicMock()
    fake_client.lock.return_value = fake_lock
    with patch("apps.backups.retention.redis.Redis.from_url", return_value=fake_client):
        with backup_and_retention_lock():
            pass
        assert apply_retention(storage=storage, daily=2, weekly=1, monthly=1) == ["bkp-old"]

    assert [m.backup_id for m in storage.list_manifests()] == ["bkp-new", "bkp-mid"]
    assert BackupRecord.objects.get(backup_id="bkp-old").deleted_from_storage_at is not None
    fake_lock.acquire.assert_called()
    fake_lock.release.assert_called()

    out = StringIO()
    with patch("apps.backups.retention.apply_retention", return_value=["x"]):
        call_command(Command(), "apply-retention", stdout=out)
    assert "1 backup(s)" in out.getvalue()
