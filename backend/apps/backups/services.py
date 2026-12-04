import os
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit
from uuid import uuid4

import psycopg
from django.utils import timezone
from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _
from psycopg import sql

from apps.backups.crypto import BackupKeyRing, decrypt_file, encrypt_file
from apps.backups.storage import BackupManifest, BackupStorage, build_storage_from_settings


class BackupOperationError(RuntimeError):
    """Raised when database dump, restore, or target validation fails."""


@dataclass(frozen=True)
class PgTarget:
    host: str
    port: int
    user: str
    password: str
    dbname: str

    def identity(self) -> tuple[str, int, str]:
        return (self.host.lower(), self.port, self.dbname)

    def env(self) -> dict[str, str]:
        return {**os.environ, "PGPASSWORD": self.password} if self.password else dict(os.environ)

    def cli_args(self) -> list[str]:
        user_args = ["-U", self.user] if self.user else []
        return ["-h", self.host, "-p", str(self.port), *user_args]


def parse_pg_url(db_url: str) -> PgTarget:
    parsed = urlsplit(db_url.strip())
    if parsed.scheme not in {"postgres", "postgresql"} or not parsed.path.strip("/"):
        raise BackupOperationError(_("Database URL must be a valid postgres:// connection string."))
    return PgTarget(
        host=parsed.hostname or "localhost",
        port=parsed.port or 5432,
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        dbname=parsed.path.lstrip("/"),
    )


def database_url_from_settings() -> str:
    from django.conf import settings

    cfg = settings.DATABASES["default"]
    user, password = quote(str(cfg.get("USER") or ""), safe=""), quote(
        str(cfg.get("PASSWORD") or ""), safe=""
    )
    host, port, name = (
        str(cfg.get("HOST") or "localhost"),
        str(cfg.get("PORT") or "5432"),
        str(cfg.get("NAME") or ""),
    )
    auth = f"{user}:{password}@" if password else (f"{user}@" if user else "")
    return f"postgres://{auth}{host}:{port}/{name}"


def list_public_tables(db_url: str) -> tuple[str, ...]:
    with psycopg.connect(db_url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
        )
        return tuple(str(row[0]) for row in cur.fetchall())


def _run_pg_tool(cmd: list[str], env: dict[str, str], label: str) -> None:
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True, env=env)
    except FileNotFoundError as exc:
        raise BackupOperationError(
            format_lazy(_("Required PostgreSQL binary not found: {tool}."), tool=label)
        ) from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or "").strip() or str(exc)
        raise BackupOperationError(
            format_lazy(_("{tool} failed: {detail}"), tool=label, detail=detail[:300])
        ) from exc


def run_pg_dump(db_url: str, output_path: Path) -> None:
    t = parse_pg_url(db_url)
    args = ["pg_dump", "--format=custom", "--no-owner", "--no-acl", *t.cli_args()]
    _run_pg_tool([*args, "-f", str(output_path), t.dbname], t.env(), "pg_dump")


def run_pg_restore(db_url: str, dump_path: Path) -> None:
    t = parse_pg_url(db_url)
    args = ["pg_restore", "--no-owner", "--no-acl", "--exit-on-error", *t.cli_args()]
    _run_pg_tool([*args, "-d", t.dbname, str(dump_path)], t.env(), "pg_restore")


def create_backup(
    *,
    storage: BackupStorage | None = None,
    key_ring: BackupKeyRing | None = None,
    db_url: str | None = None,
    use_lock: bool = True,
    sync_record: bool = True,
    apply_retention_policy: bool = True,
    record_execution: bool | None = None,
) -> BackupManifest:
    if record_execution is None and sync_record:
        from apps.backups.alerts import track_operation
        from apps.backups.models import BackupAlert, BackupExecution

        return track_operation(
            operation=BackupExecution.Operation.BACKUP,
            condition=BackupAlert.Condition.BACKUP_EXECUTION,
            action=lambda: create_backup(
                storage=storage,
                key_ring=key_ring,
                db_url=db_url,
                use_lock=use_lock,
                sync_record=sync_record,
                apply_retention_policy=apply_retention_policy,
                record_execution=False,
            ),
            backup_id_getter=lambda m: m.backup_id,
        )

    if use_lock:
        from apps.backups.retention import backup_and_retention_lock

        with backup_and_retention_lock():
            return create_backup(
                storage=storage,
                key_ring=key_ring,
                db_url=db_url,
                use_lock=False,
                sync_record=sync_record,
                apply_retention_policy=apply_retention_policy,
                record_execution=False,
            )

    resolved_storage = storage or build_storage_from_settings()
    resolved_ring = key_ring or BackupKeyRing.from_settings()
    resolved_db_url = db_url or database_url_from_settings()
    now = datetime.now(UTC)
    backup_id = f"{now:%Y%m%dT%H%M%SZ}-{uuid4().hex[:8]}"
    expected_tables = list_public_tables(resolved_db_url)

    with tempfile.TemporaryDirectory(prefix="confiabilidad-bkp-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        dump_path = tmp_root / f"{backup_id}.dump"
        enc_path = tmp_root / f"{backup_id}.dump.enc"
        run_pg_dump(resolved_db_url, dump_path)
        key_id = encrypt_file(dump_path, enc_path, resolved_ring)
        # Borramos el volcado sin cifrar inmediatamente antes de transferir.
        dump_path.unlink(missing_ok=True)
        manifest = BackupManifest(
            backup_id=backup_id,
            created_at=now.isoformat(),
            size_bytes=0,
            sha256="",
            key_id=key_id,
            expected_tables=expected_tables,
            storage_location="",
        )
        stored = resolved_storage.upload_backup(enc_path, manifest)

    if sync_record:
        from apps.backups.models import BackupRecord

        BackupRecord.objects.update_or_create(
            backup_id=stored.backup_id,
            defaults={
                "created_at": datetime.fromisoformat(stored.created_at),
                "size_bytes": stored.size_bytes,
                "sha256": stored.sha256,
                "key_id": stored.key_id,
                "storage_location": stored.storage_location,
            },
        )
    if apply_retention_policy:
        from apps.backups.retention import apply_retention

        apply_retention(storage=resolved_storage, use_lock=False)
    return stored


def list_external_backups(*, storage: BackupStorage | None = None) -> list[BackupManifest]:
    return (storage or build_storage_from_settings()).list_manifests()


def restore_backup(
    *,
    target_db_url: str,
    backup_id: str | None = None,
    storage: BackupStorage | None = None,
    key_ring: BackupKeyRing | None = None,
    production_db_url: str | None = None,
    confirm_target_not_empty: bool = False,
    confirm_production_overwrite: bool = False,
) -> BackupManifest:
    resolved_storage = storage or build_storage_from_settings()
    resolved_ring = key_ring or BackupKeyRing.from_settings()
    resolved_prod_url = production_db_url or database_url_from_settings()

    if (
        parse_pg_url(target_db_url).identity() == parse_pg_url(resolved_prod_url).identity()
        and not confirm_production_overwrite
    ):
        raise BackupOperationError(
            _("Refusing to restore onto the configured production database without confirmation.")
        )
    if (
        list_public_tables(target_db_url)
        and not confirm_target_not_empty
        and not confirm_production_overwrite
    ):
        raise BackupOperationError(
            _("Target database is not empty; confirm overwrite to restore into it.")
        )

    manifests = resolved_storage.list_manifests()
    manifest = (
        manifests[0]
        if (backup_id is None and manifests)
        else next((m for m in manifests if m.backup_id == backup_id), None)
    )
    if manifest is None:
        raise BackupOperationError(_("Requested backup was not found in external storage."))

    with tempfile.TemporaryDirectory(prefix="confiabilidad-rst-") as tmp_dir:
        tmp_root = Path(tmp_dir)
        enc_path = tmp_root / f"{manifest.backup_id}.dump.enc"
        dump_path = tmp_root / f"{manifest.backup_id}.dump"
        resolved_storage.download_backup(manifest.backup_id, enc_path)
        decrypt_file(enc_path, dump_path, resolved_ring)
        run_pg_restore(target_db_url, dump_path)
    return manifest


def _db_url_with_name(base_url: str, dbname: str) -> str:
    t = parse_pg_url(base_url)
    user, pwd = quote(t.user, safe=""), quote(t.password, safe="")
    auth = f"{user}:{pwd}@" if pwd else (f"{user}@" if user else "")
    return f"postgres://{auth}{t.host}:{t.port}/{dbname}"


def _create_temp_database(server_url: str, dbname: str) -> str:
    with psycopg.connect(_db_url_with_name(server_url, "postgres"), autocommit=True) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
    return _db_url_with_name(server_url, dbname)


def _drop_temp_database(server_url: str, dbname: str) -> None:
    with psycopg.connect(_db_url_with_name(server_url, "postgres"), autocommit=True) as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(dbname))
        )


def _check_restored_integrity(temp_db_url: str, expected_tables: tuple[str, ...]) -> None:
    actual = list_public_tables(temp_db_url)
    missing = sorted(set(expected_tables) - set(actual))
    if missing:
        raise BackupOperationError(
            format_lazy(
                _("Restored database is missing tables: {tables}."), tables=", ".join(missing)
            )
        )
    with psycopg.connect(temp_db_url) as conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
        cur.execute("SELECT conname FROM pg_constraint WHERE NOT convalidated")
        invalid = [str(row[0]) for row in cur.fetchall()]
        if invalid:
            raise BackupOperationError(
                format_lazy(
                    _("Restored database has unvalidated constraints: {names}."),
                    names=", ".join(invalid),
                )
            )
        for table in actual:
            cur.execute(sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(sql.Identifier(table)))


def _sync_verification_status(
    manifest: BackupManifest, *, status: str, error_summary: str = ""
) -> None:
    from apps.backups.models import BackupRecord

    now = timezone.now()
    defaults: dict[str, object] = {
        "created_at": datetime.fromisoformat(manifest.created_at),
        "size_bytes": manifest.size_bytes,
        "sha256": manifest.sha256,
        "key_id": manifest.key_id,
        "storage_location": manifest.storage_location,
        "verification_status": status,
        "error_summary": error_summary,
    }
    if status == BackupRecord.VerificationStatus.VERIFIED:
        defaults["last_verified_at"] = now
    BackupRecord.objects.update_or_create(backup_id=manifest.backup_id, defaults=defaults)


def run_restore_verification(
    *,
    backup_id: str | None = None,
    storage: BackupStorage | None = None,
    key_ring: BackupKeyRing | None = None,
    test_server_url: str | None = None,
    production_db_url: str | None = None,
) -> BackupManifest:
    from django.conf import settings

    from apps.backups.alerts import record_operation_failure, record_operation_success
    from apps.backups.models import BackupAlert, BackupExecution, BackupRecord
    from apps.core.maintenance import summarize_error

    started_at = timezone.now()
    resolved_storage = storage or build_storage_from_settings()
    resolved_ring = key_ring or BackupKeyRing.from_settings()
    resolved_prod = production_db_url or database_url_from_settings()
    resolved_server = (
        test_server_url or str(settings.BACKUP_RESTORE_TEST_DB_URL).strip() or resolved_prod
    )
    manifests = resolved_storage.list_manifests()
    candidates = [m for m in manifests if m.backup_id == backup_id] if backup_id else manifests
    if not candidates:
        err = BackupOperationError(_("No backups available to verify."))
        record_operation_failure(
            operation=BackupExecution.Operation.RESTORE_VERIFY,
            condition=BackupAlert.Condition.RESTORE_VERIFY_EXECUTION,
            started_at=started_at,
            exc=err,
        )
        raise err

    last_error: Exception | None = None
    for candidate in candidates:
        temp_dbname = f"restore_verify_{uuid4().hex[:12]}"
        temp_url = _create_temp_database(resolved_server, temp_dbname)
        try:
            restore_backup(
                target_db_url=temp_url,
                backup_id=candidate.backup_id,
                storage=resolved_storage,
                key_ring=resolved_ring,
                production_db_url=resolved_prod,
            )
            _check_restored_integrity(temp_url, candidate.expected_tables)
            _sync_verification_status(candidate, status=BackupRecord.VerificationStatus.VERIFIED)
            record_operation_success(
                operation=BackupExecution.Operation.RESTORE_VERIFY,
                condition=BackupAlert.Condition.RESTORE_VERIFY_EXECUTION,
                started_at=started_at,
                backup_id=candidate.backup_id,
            )
            return candidate
        except Exception as exc:
            last_error = exc
            _sync_verification_status(
                candidate,
                status=BackupRecord.VerificationStatus.FAILED,
                error_summary=summarize_error(exc),
            )
        finally:
            _drop_temp_database(resolved_server, temp_dbname)

    final_err = BackupOperationError(
        format_lazy(
            _("Restore verification failed for all candidate backups: {detail}"),
            detail=summarize_error(last_error) if last_error else "",
        )
    )
    record_operation_failure(
        operation=BackupExecution.Operation.RESTORE_VERIFY,
        condition=BackupAlert.Condition.RESTORE_VERIFY_EXECUTION,
        started_at=started_at,
        exc=final_err,
    )
    raise final_err from last_error
