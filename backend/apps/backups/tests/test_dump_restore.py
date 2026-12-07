import base64
from pathlib import Path
from unittest.mock import patch

import pytest
from django.conf import settings

from apps.backups.crypto import BackupKeyRing
from apps.backups.services import BackupOperationError, create_backup, restore_backup
from apps.backups.storage import FilesystemBackupStorage

_ISOLATED = {"use_lock": False, "sync_record": False, "apply_retention_policy": False}


def _ring(key_id: str = "k1", byte_val: int = 7) -> BackupKeyRing:
    return BackupKeyRing.from_config(
        f"{key_id}:{base64.b64encode(bytes([byte_val]) * 32).decode('ascii')}", []
    )


def test_create_backup_encrypts_stores_and_cleans_temp_files(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "external")
    ring = _ring()
    seen: list[str] = []

    def fake_dump(db_url: str, out: Path) -> None:
        seen.append(db_url)
        out.write_bytes(b"PGDMP-PLAINTEXT-PAYLOAD")

    with (
        patch("apps.backups.services.list_public_tables", return_value=("accounts_user",)),
        patch("apps.backups.services.run_pg_dump", side_effect=fake_dump),
    ):
        manifest = create_backup(
            storage=storage,
            key_ring=ring,
            db_url="postgres://u:secret@db:5432/prod_db",
            **_ISOLATED,
        )

    assert manifest.key_id == "k1" and manifest.expected_tables == ("accounts_user",)
    assert b"PGDMP-PLAINTEXT-PAYLOAD" not in Path(manifest.storage_location).read_bytes()
    assert [m.backup_id for m in storage.list_manifests()] == [manifest.backup_id]
    assert seen == ["postgres://u:secret@db:5432/prod_db"]

    with (
        patch("apps.backups.services.list_public_tables", return_value=()),
        patch("apps.backups.services.run_pg_dump", side_effect=fake_dump),
        patch("apps.backups.retention.apply_retention", return_value=[]) as mock_ret,
    ):
        create_backup(
            storage=storage,
            key_ring=ring,
            db_url="postgres://u:secret@db:5432/prod_db",
            use_lock=False,
            sync_record=False,
        )
    mock_ret.assert_called_once_with(storage=storage, use_lock=False)


def test_create_backup_cleans_up_if_upload_fails(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "external")
    work_dirs: list[Path] = []

    def fake_dump(_db_url: str, out: Path) -> None:
        work_dirs.append(out.parent)
        out.write_bytes(b"PGDMP-DATA")

    with (
        patch("apps.backups.services.list_public_tables", return_value=()),
        patch("apps.backups.services.run_pg_dump", side_effect=fake_dump),
        patch.object(storage, "upload_backup", side_effect=RuntimeError("network down")),
        pytest.raises(RuntimeError, match="network down"),
    ):
        create_backup(
            storage=storage, key_ring=_ring(), db_url="postgres://u:p@db:5432/prod_db", **_ISOLATED
        )

    assert len(work_dirs) == 1 and not work_dirs[0].exists()
    assert storage.list_manifests() == []


def test_restore_backup_discovers_external_and_enforces_target_safeguards(tmp_path: Path) -> None:
    storage = FilesystemBackupStorage(tmp_path / "external")
    ring = _ring("k1", 1)
    with (
        patch("apps.backups.services.list_public_tables", return_value=("core_demorecord",)),
        patch(
            "apps.backups.services.run_pg_dump",
            side_effect=lambda _u, out: out.write_bytes(b"PGDMP-RESTORE-BYTES"),
        ),
    ):
        created = create_backup(
            storage=storage, key_ring=ring, db_url="postgres://u:p@db:5432/prod_db", **_ISOLATED
        )

    with pytest.raises(BackupOperationError) as prod_err:
        restore_backup(
            target_db_url="postgresql://other@db/prod_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
            storage=storage,
            key_ring=ring,
        )
    if settings.configured:
        assert "production" in str(prod_err.value)

    with (
        patch("apps.backups.services.list_public_tables", return_value=("existing_table",)),
        pytest.raises(BackupOperationError) as nonempty_err,
    ):
        restore_backup(
            target_db_url="postgres://u:p@db:5432/clean_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
            storage=storage,
            key_ring=ring,
        )
    if settings.configured:
        assert "not empty" in str(nonempty_err.value)

    rotated = BackupKeyRing.from_config(
        "k2:" + base64.b64encode(b"\x02" * 32).decode("ascii"),
        ["k1:" + base64.b64encode(b"\x01" * 32).decode("ascii")],
    )
    restored_bytes: list[bytes] = []
    with (
        patch("apps.backups.services.list_public_tables", return_value=()),
        patch(
            "apps.backups.services.run_pg_restore",
            side_effect=lambda _u, dump: restored_bytes.append(dump.read_bytes()),
        ),
    ):
        restored = restore_backup(
            target_db_url="postgres://u:p@db:5432/clean_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
            storage=storage,
            key_ring=rotated,
        )

    assert restored.backup_id == created.backup_id and restored_bytes == [b"PGDMP-RESTORE-BYTES"]

    with (
        patch("apps.backups.services.list_public_tables", return_value=("existing_table",)),
        patch("apps.backups.services.run_pg_restore") as mock_pg_restore,
    ):
        restore_backup(
            target_db_url="postgres://u:p@db:5432/clean_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
            storage=storage,
            key_ring=rotated,
            confirm_target_not_empty=True,
        )
        restore_backup(
            target_db_url="postgres://u:p@db:5432/prod_db",
            production_db_url="postgres://u:p@db:5432/prod_db",
            storage=storage,
            key_ring=rotated,
            confirm_production_overwrite=True,
        )
    assert mock_pg_restore.call_count == 2
