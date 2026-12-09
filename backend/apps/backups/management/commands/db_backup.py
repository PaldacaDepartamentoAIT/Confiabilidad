from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils.translation import gettext_lazy as _

from apps.backups.crypto import BackupCryptoError
from apps.backups.services import (
    BackupOperationError,
    create_backup,
    list_external_backups,
    restore_backup,
    run_restore_verification,
)
from apps.backups.storage import BackupStorageError


class Command(BaseCommand):
    help = "Operate encrypted database backups, discovery, verification, and restore."

    def add_arguments(self, parser: CommandParser) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        backup_cmd = sub.add_parser("backup", help="Create and upload a new encrypted backup.")
        backup_cmd.add_argument("--async", dest="run_async", action="store_true")
        sub.add_parser("apply-retention", help="Apply staggered retention policy.")
        sub.add_parser("status", help="Show last backup/verification executions and open alerts.")
        sub.add_parser("check-windows", help="Evaluate RPO and restore verification deadlines.")
        verify_cmd = sub.add_parser("verify-restore", help="Verify restore in a clean temp DB.")
        verify_cmd.add_argument("--backup-id", default=None)
        verify_cmd.add_argument("--async", dest="run_async", action="store_true")
        list_cmd = sub.add_parser("list", help="List backups and verification status.")
        list_cmd.add_argument("--source", choices=("external", "db", "all"), default="external")
        restore_cmd = sub.add_parser("restore", help="Restore an encrypted backup to a target DB.")
        restore_cmd.add_argument("--target-database-url", required=True)
        restore_cmd.add_argument("--backup-id", default=None)
        restore_cmd.add_argument("--confirm-target-not-empty", action="store_true")
        restore_cmd.add_argument("--confirm-production-overwrite", action="store_true")

    def _print_list(self, source: str) -> None:
        if source == "db":
            from apps.backups.models import BackupRecord

            rows = list(BackupRecord.objects.filter(deleted_from_storage_at__isnull=True))
            if not rows:
                self.stdout.write("No active backup records found in database.")
                return
            verified_count = sum(1 for row in rows if row.is_verified)
            for row in rows:
                self.stdout.write(
                    f"{row.backup_id} | {row.created_at.isoformat()} | "
                    f"status={row.verification_status} | key={row.key_id} | "
                    f"{row.size_bytes} B | {row.storage_location}"
                )
            self.stdout.write(f"Verified backups: {verified_count} / {len(rows)}")
            return

        manifests = list_external_backups()
        if not manifests:
            self.stdout.write("No backups found.")
            return
        statuses: dict[str, str] = {}
        if source == "all":
            from apps.backups.models import BackupRecord

            statuses = dict(BackupRecord.objects.values_list("backup_id", "verification_status"))
        for m in manifests:
            st = f" | status={statuses[m.backup_id]}" if m.backup_id in statuses else ""
            self.stdout.write(
                f"{m.backup_id} | {m.created_at}{st} | key={m.key_id} | "
                f"{m.size_bytes} B | {m.storage_location}"
            )
        if source == "all":
            verified_count = sum(1 for m in manifests if statuses.get(m.backup_id) == "verified")
            self.stdout.write(f"Verified backups: {verified_count} / {len(manifests)}")

    def _print_status(self) -> None:
        from apps.backups.models import BackupAlert, BackupExecution, BackupRecord

        execs = {row.operation: row for row in BackupExecution.objects.all()}
        for op in BackupExecution.Operation:
            row = execs.get(op.value)
            if row is None:
                self.stdout.write(f"{op.value}: no executions recorded")
            else:
                self.stdout.write(
                    f"{op.value}: {row.status} at {row.finished_at.isoformat()} "
                    f"(backup={row.backup_id or '-'})"
                )
        active = BackupRecord.objects.filter(deleted_from_storage_at__isnull=True)
        verified = active.filter(
            verification_status=BackupRecord.VerificationStatus.VERIFIED
        ).count()
        open_alerts = list(BackupAlert.objects.filter(resolved_at__isnull=True))
        self.stdout.write(f"Verified backups: {verified} / {active.count()}")
        self.stdout.write(f"Open alerts: {len(open_alerts)}")
        for alert in open_alerts:
            self.stdout.write(f"- [{alert.condition}] {alert.error_summary}")

    def handle(self, *args: Any, **options: Any) -> None:
        action = str(options["action"])
        try:
            if action == "backup":
                if options.get("run_async"):
                    from apps.backups.tasks import run_scheduled_backup

                    async_res = run_scheduled_backup.delay()
                    self.stdout.write(f"Enqueued backup task: {async_res.id}")
                else:
                    m = create_backup()
                    self.stdout.write(
                        f"Backup created: {m.backup_id} ({m.size_bytes} bytes, key={m.key_id})"
                    )
            elif action == "apply-retention":
                from apps.backups.retention import apply_retention

                deleted = apply_retention()
                self.stdout.write(f"Retention purged {len(deleted)} backup(s).")
            elif action == "verify-restore":
                if options.get("run_async"):
                    if options["backup_id"] is not None:
                        raise CommandError(_("--async cannot be combined with --backup-id."))
                    from apps.backups.tasks import run_scheduled_restore_verification

                    async_res = run_scheduled_restore_verification.delay()
                    self.stdout.write(f"Enqueued restore verification task: {async_res.id}")
                else:
                    m = run_restore_verification(backup_id=options["backup_id"])
                    self.stdout.write(
                        f"Verified restore for backup {m.backup_id} (key={m.key_id})."
                    )
            elif action == "status":
                self._print_status()
            elif action == "check-windows":
                from apps.backups.alerts import check_overdue_windows

                res = check_overdue_windows()
                self.stdout.write(
                    f"RPO overdue: {res['rpo_overdue']} | "
                    f"Restore verify overdue: {res['restore_verify_overdue']}"
                )
            elif action == "list":
                self._print_list(str(options["source"]))
            elif action == "restore":
                m = restore_backup(
                    target_db_url=str(options["target_database_url"]),
                    backup_id=options["backup_id"],
                    confirm_target_not_empty=bool(options["confirm_target_not_empty"]),
                    confirm_production_overwrite=bool(options["confirm_production_overwrite"]),
                )
                self.stdout.write(f"Restored backup {m.backup_id} into target database.")
        except (BackupCryptoError, BackupStorageError, BackupOperationError) as exc:
            raise CommandError(str(exc)) from exc
