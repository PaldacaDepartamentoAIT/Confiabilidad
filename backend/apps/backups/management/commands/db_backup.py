from typing import Any

from django.core.management.base import BaseCommand, CommandError, CommandParser

from apps.backups.crypto import BackupCryptoError
from apps.backups.services import (
    BackupOperationError,
    create_backup,
    list_external_backups,
    restore_backup,
)
from apps.backups.storage import BackupStorageError


class Command(BaseCommand):
    help = "Operate encrypted database backups, discovery, and clean-environment restore."

    def add_arguments(self, parser: CommandParser) -> None:
        sub = parser.add_subparsers(dest="action", required=True)
        sub.add_parser("backup", help="Create and upload a new encrypted backup.")
        sub.add_parser("apply-retention", help="Apply staggered retention policy.")
        list_cmd = sub.add_parser("list", help="List backups discovered in external storage.")
        list_cmd.add_argument("--source", choices=("external",), default="external")
        restore_cmd = sub.add_parser("restore", help="Restore an encrypted backup to a target DB.")
        restore_cmd.add_argument("--target-database-url", required=True)
        restore_cmd.add_argument("--backup-id", default=None)
        restore_cmd.add_argument("--confirm-target-not-empty", action="store_true")
        restore_cmd.add_argument("--confirm-production-overwrite", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        action = str(options["action"])
        try:
            if action == "backup":
                m = create_backup()
                self.stdout.write(
                    f"Backup created: {m.backup_id} ({m.size_bytes} bytes, key={m.key_id})"
                )
                return
            if action == "apply-retention":
                from apps.backups.retention import apply_retention

                deleted = apply_retention()
                self.stdout.write(f"Retention purged {len(deleted)} backup(s).")
                return
            if action == "list":
                manifests = list_external_backups()
                if not manifests:
                    self.stdout.write("No backups found.")
                    return
                for m in manifests:
                    self.stdout.write(
                        f"{m.backup_id} | {m.created_at} | key={m.key_id} | "
                        f"{m.size_bytes} B | {m.storage_location}"
                    )
                return
            if action == "restore":
                m = restore_backup(
                    target_db_url=str(options["target_database_url"]),
                    backup_id=options["backup_id"],
                    confirm_target_not_empty=bool(options["confirm_target_not_empty"]),
                    confirm_production_overwrite=bool(options["confirm_production_overwrite"]),
                )
                self.stdout.write(f"Restored backup {m.backup_id} into target database.")
        except (BackupCryptoError, BackupStorageError, BackupOperationError) as exc:
            raise CommandError(str(exc)) from exc
