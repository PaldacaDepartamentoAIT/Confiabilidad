import io
import json
from pathlib import Path
from typing import Any

import pytest

from apps.backups.storage import (
    BackupManifest,
    BackupStorageError,
    FilesystemBackupStorage,
    S3BackupStorage,
)
from apps.core.fingerprints import sha256_file


class _FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def upload_file(self, filename: str, bucket: str, key: str) -> None:
        self.objects[f"{bucket}/{key}"] = Path(filename).read_bytes()

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        full_key = f"{bucket}/{key}"
        if full_key not in self.objects:
            raise FileNotFoundError(key)
        Path(filename).write_bytes(self.objects[full_key])

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[f"{Bucket}/{Key}"] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        return {"Body": io.BytesIO(self.objects[f"{Bucket}/{Key}"])}

    def list_objects_v2(self, *, Bucket: str, Prefix: str, **kwargs: Any) -> dict[str, Any]:
        prefix = f"{Bucket}/{Prefix}"
        keys = [k[len(Bucket) + 1 :] for k in sorted(self.objects) if k.startswith(prefix)]
        return {"Contents": [{"Key": key} for key in keys], "IsTruncated": False}

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop(f"{Bucket}/{Key}", None)


def _manifest(backup_id: str, created_at: str, enc_path: Path) -> BackupManifest:
    return BackupManifest(
        backup_id=backup_id,
        created_at=created_at,
        size_bytes=enc_path.stat().st_size,
        sha256=sha256_file(enc_path),
        key_id="k1",
        expected_tables=("accounts_user", "core_demorecord"),
        storage_location="",
    )


def test_filesystem_storage_upload_list_download_and_delete(tmp_path: Path) -> None:
    storage_dir = tmp_path / "external_store"
    storage = FilesystemBackupStorage(storage_dir)
    src1 = tmp_path / "b1.enc"
    src1.write_bytes(b"cipher-1")
    src2 = tmp_path / "b2.enc"
    src2.write_bytes(b"cipher-2")
    storage.upload_backup(src1, _manifest("bkp-1", "2026-11-29T10:00:00+00:00", src1))
    storage.upload_backup(src2, _manifest("bkp-2", "2026-11-30T10:00:00+00:00", src2))
    manifests = storage.list_manifests()
    assert [m.backup_id for m in manifests] == ["bkp-2", "bkp-1"]
    assert manifests[0].expected_tables == ("accounts_user", "core_demorecord")
    dest = tmp_path / "downloads" / "bkp-1.enc"
    assert storage.download_backup("bkp-1", dest).backup_id == "bkp-1"
    assert dest.read_bytes() == b"cipher-1"
    storage.delete_backup("bkp-1")
    assert [m.backup_id for m in storage.list_manifests()] == ["bkp-2"]


def test_storage_rejects_corrupted_artifact_and_cleans_temp_files(tmp_path: Path) -> None:
    storage_dir = tmp_path / "external_store"
    storage = FilesystemBackupStorage(storage_dir)
    src = tmp_path / "b1.enc"
    src.write_bytes(b"cipher-ok")
    storage.upload_backup(src, _manifest("bkp-1", "2026-11-30T10:00:00+00:00", src))
    (storage_dir / "bkp-1.dump.enc").write_bytes(b"cipher-corrupted")
    download_dir = tmp_path / "dl"
    dest = download_dir / "bkp-1.enc"
    with pytest.raises(BackupStorageError):
        storage.download_backup("bkp-1", dest)
    assert not dest.exists()
    assert not download_dir.exists() or list(download_dir.glob("*.tmp")) == []


def test_s3_storage_upload_discover_verify_and_delete(tmp_path: Path) -> None:
    fake = _FakeS3Client()
    storage = S3BackupStorage(bucket="prod-backups", prefix="pg", client=fake)
    src = tmp_path / "b1.enc"
    src.write_bytes(b"s3-encrypted-bytes")
    storage.upload_backup(src, _manifest("bkp-s3", "2026-11-30T12:00:00+00:00", src))
    listed = storage.list_manifests()
    assert [m.backup_id for m in listed] == ["bkp-s3"]
    assert json.loads(fake.objects["prod-backups/pg/bkp-s3.manifest.json"])["key_id"] == "k1"
    out = tmp_path / "s3_out.enc"
    storage.download_backup("bkp-s3", out)
    assert out.read_bytes() == b"s3-encrypted-bytes"
    fake.objects["prod-backups/pg/bkp-s3.dump.enc"] = b"tampered"
    bad_out = tmp_path / "s3_bad.enc"
    with pytest.raises(BackupStorageError):
        storage.download_backup("bkp-s3", bad_out)
    assert not bad_out.exists()
    storage.delete_backup("bkp-s3")
    assert storage.list_manifests() == []
