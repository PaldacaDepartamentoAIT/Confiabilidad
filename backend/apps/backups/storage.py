import json
import os
import shutil
from collections.abc import Callable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any, Protocol

from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from apps.core.fingerprints import sha256_file

MANIFEST_SUFFIX = ".manifest.json"
ARTIFACT_SUFFIX = ".dump.enc"


class BackupStorageError(RuntimeError):
    """Raised when backup storage upload, discovery, or integrity verification fails."""


@dataclass(frozen=True)
class BackupManifest:
    """Self-discoverable metadata stored alongside an encrypted backup artifact."""

    backup_id: str
    created_at: str
    size_bytes: int
    sha256: str
    key_id: str
    expected_tables: tuple[str, ...]
    storage_location: str
    format_version: int = 1

    def to_json_bytes(self) -> bytes:
        data = asdict(self)
        data["expected_tables"] = list(self.expected_tables)
        return json.dumps(data, sort_keys=True).encode("utf-8")

    @classmethod
    def from_json_bytes(cls, raw: bytes, *, storage_location: str) -> "BackupManifest":
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise BackupStorageError(_("Invalid backup manifest JSON.")) from exc
        if not isinstance(data, dict):
            raise BackupStorageError(_("Backup manifest must be a JSON object."))
        try:
            return cls(
                backup_id=str(data["backup_id"]),
                created_at=str(data["created_at"]),
                size_bytes=int(data["size_bytes"]),
                sha256=str(data["sha256"]),
                key_id=str(data["key_id"]),
                expected_tables=tuple(str(t) for t in data.get("expected_tables", ())),
                storage_location=str(data.get("storage_location") or storage_location),
                format_version=int(data.get("format_version", 1)),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise BackupStorageError(_("Backup manifest is missing required fields.")) from exc


class BackupStorage(Protocol):
    def upload_backup(self, encrypted_file: Path, manifest: BackupManifest) -> BackupManifest: ...
    def list_manifests(self) -> list[BackupManifest]: ...
    def download_backup(self, backup_id: str, dest_path: Path) -> BackupManifest: ...
    def delete_backup(self, backup_id: str) -> None: ...


class _S3Client(Protocol):
    def upload_file(self, filename: str, bucket: str, key: str) -> None: ...
    def download_file(self, bucket: str, key: str, filename: str) -> None: ...
    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> Any: ...
    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]: ...
    def list_objects_v2(self, *, Bucket: str, Prefix: str, **kwargs: Any) -> dict[str, Any]: ...
    def delete_object(self, *, Bucket: str, Key: str) -> Any: ...


def _download_verified(
    dest_path: Path, manifest: BackupManifest, fetcher: Callable[[Path], object]
) -> None:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = dest_path.with_name(f".{dest_path.name}.{os.getpid()}.tmp")
    try:
        fetcher(temp_path)
        if sha256_file(temp_path) != manifest.sha256:
            raise BackupStorageError(
                format_lazy(
                    _("Backup integrity check failed for {backup_id}."),
                    backup_id=manifest.backup_id,
                )
            )
        os.replace(temp_path, dest_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def _finalize_manifest(
    encrypted_file: Path, manifest: BackupManifest, storage_location: str
) -> BackupManifest:
    return replace(
        manifest,
        size_bytes=encrypted_file.stat().st_size,
        sha256=sha256_file(encrypted_file),
        storage_location=storage_location,
    )


def _sorted_manifests(manifests: list[BackupManifest]) -> list[BackupManifest]:
    return sorted(manifests, key=lambda item: (item.created_at, item.backup_id), reverse=True)


class FilesystemBackupStorage:
    """Isolated directory/volume backup storage for development and automated tests."""

    def __init__(self, base_dir: Path) -> None:
        if not str(base_dir).strip():
            raise BackupStorageError(_("BACKUP_LOCAL_DIR must not be empty."))
        self.base_dir = base_dir

    def _artifact_path(self, backup_id: str) -> Path:
        return self.base_dir / f"{backup_id}{ARTIFACT_SUFFIX}"

    def _manifest_path(self, backup_id: str) -> Path:
        return self.base_dir / f"{backup_id}{MANIFEST_SUFFIX}"

    def upload_backup(self, encrypted_file: Path, manifest: BackupManifest) -> BackupManifest:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        artifact_path = self._artifact_path(manifest.backup_id)
        manifest_path = self._manifest_path(manifest.backup_id)
        stored = _finalize_manifest(encrypted_file, manifest, str(artifact_path))
        tmp_art = artifact_path.with_name(f".{artifact_path.name}.{os.getpid()}.tmp")
        tmp_man = manifest_path.with_name(f".{manifest_path.name}.{os.getpid()}.tmp")
        try:
            shutil.copyfile(encrypted_file, tmp_art)
            os.replace(tmp_art, artifact_path)
            tmp_man.write_bytes(stored.to_json_bytes())
            os.replace(tmp_man, manifest_path)
        except Exception:
            tmp_art.unlink(missing_ok=True)
            tmp_man.unlink(missing_ok=True)
            raise
        return stored

    def list_manifests(self) -> list[BackupManifest]:
        if not self.base_dir.exists():
            return []
        return _sorted_manifests(
            [
                BackupManifest.from_json_bytes(path.read_bytes(), storage_location=str(path))
                for path in self.base_dir.glob(f"*{MANIFEST_SUFFIX}")
            ]
        )

    def download_backup(self, backup_id: str, dest_path: Path) -> BackupManifest:
        manifest_path = self._manifest_path(backup_id)
        artifact_path = self._artifact_path(backup_id)
        if not manifest_path.is_file() or not artifact_path.is_file():
            raise BackupStorageError(
                format_lazy(_("Backup {backup_id} not found in storage."), backup_id=backup_id)
            )
        manifest = BackupManifest.from_json_bytes(
            manifest_path.read_bytes(), storage_location=str(artifact_path)
        )
        _download_verified(dest_path, manifest, lambda tmp: shutil.copyfile(artifact_path, tmp))
        return manifest

    def delete_backup(self, backup_id: str) -> None:
        # Borra primero el manifiesto para no dejar un respaldo listado sin artefacto.
        self._manifest_path(backup_id).unlink(missing_ok=True)
        self._artifact_path(backup_id).unlink(missing_ok=True)


class S3BackupStorage:
    """External S3-compatible object storage backend."""

    def __init__(self, *, bucket: str, prefix: str, client: _S3Client) -> None:
        if not bucket.strip():
            raise BackupStorageError(_("BACKUP_S3_BUCKET must not be empty."))
        self.bucket = bucket.strip()
        self.prefix = prefix.strip("/")
        self.client = client

    def _key(self, filename: str) -> str:
        return f"{self.prefix}/{filename}" if self.prefix else filename

    def upload_backup(self, encrypted_file: Path, manifest: BackupManifest) -> BackupManifest:
        artifact_key = self._key(f"{manifest.backup_id}{ARTIFACT_SUFFIX}")
        manifest_key = self._key(f"{manifest.backup_id}{MANIFEST_SUFFIX}")
        stored = _finalize_manifest(encrypted_file, manifest, f"s3://{self.bucket}/{artifact_key}")
        self.client.upload_file(str(encrypted_file), self.bucket, artifact_key)
        self.client.put_object(
            Bucket=self.bucket,
            Key=manifest_key,
            Body=stored.to_json_bytes(),
            ContentType="application/json",
        )
        return stored

    def list_manifests(self) -> list[BackupManifest]:
        prefix = f"{self.prefix}/" if self.prefix else ""
        manifests: list[BackupManifest] = []
        token: str | None = None
        while True:
            kwargs: dict[str, Any] = {"Bucket": self.bucket, "Prefix": prefix}
            if token is not None:
                kwargs["ContinuationToken"] = token
            resp = self.client.list_objects_v2(**kwargs)
            for entry in resp.get("Contents", []):
                key = str(entry["Key"])
                if key.endswith(MANIFEST_SUFFIX):
                    raw = self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
                    manifests.append(
                        BackupManifest.from_json_bytes(
                            raw, storage_location=f"s3://{self.bucket}/{key}"
                        )
                    )
            if not resp.get("IsTruncated"):
                break
            token = str(resp.get("NextContinuationToken") or "")
        return _sorted_manifests(manifests)

    def download_backup(self, backup_id: str, dest_path: Path) -> BackupManifest:
        artifact_key = self._key(f"{backup_id}{ARTIFACT_SUFFIX}")
        manifest_key = self._key(f"{backup_id}{MANIFEST_SUFFIX}")
        try:
            raw_manifest = self.client.get_object(Bucket=self.bucket, Key=manifest_key)[
                "Body"
            ].read()
        except Exception as exc:
            raise BackupStorageError(
                format_lazy(_("Backup {backup_id} not found in S3 storage."), backup_id=backup_id)
            ) from exc
        manifest = BackupManifest.from_json_bytes(
            raw_manifest, storage_location=f"s3://{self.bucket}/{artifact_key}"
        )
        _download_verified(
            dest_path,
            manifest,
            lambda tmp: self.client.download_file(self.bucket, artifact_key, str(tmp)),
        )
        return manifest

    def delete_backup(self, backup_id: str) -> None:
        for suffix in (MANIFEST_SUFFIX, ARTIFACT_SUFFIX):
            self.client.delete_object(Bucket=self.bucket, Key=self._key(f"{backup_id}{suffix}"))


def build_storage_from_settings() -> BackupStorage:
    from django.conf import settings

    backend = str(settings.BACKUP_STORAGE_BACKEND).strip().lower()
    if backend == "filesystem":
        return FilesystemBackupStorage(Path(str(settings.BACKUP_LOCAL_DIR)))
    if backend == "s3":
        import boto3

        client = boto3.client(
            "s3",
            endpoint_url=str(settings.BACKUP_S3_ENDPOINT_URL).strip() or None,
            region_name=str(settings.BACKUP_S3_REGION).strip() or None,
            aws_access_key_id=str(settings.BACKUP_S3_ACCESS_KEY_ID),
            aws_secret_access_key=str(settings.BACKUP_S3_SECRET_ACCESS_KEY),
        )
        return S3BackupStorage(
            bucket=str(settings.BACKUP_S3_BUCKET),
            prefix=str(settings.BACKUP_S3_PREFIX),
            client=client,
        )
    raise BackupStorageError(_("Unsupported BACKUP_STORAGE_BACKEND."))
