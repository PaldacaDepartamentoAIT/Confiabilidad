from celery import shared_task

from apps.backups.alerts import check_overdue_windows
from apps.backups.services import create_backup, run_restore_verification


@shared_task  # type: ignore[untyped-decorator]
def run_scheduled_backup() -> str:
    manifest = create_backup()
    return manifest.backup_id


@shared_task  # type: ignore[untyped-decorator]
def run_scheduled_restore_verification() -> str:
    manifest = run_restore_verification()
    return manifest.backup_id


@shared_task  # type: ignore[untyped-decorator]
def check_backup_windows() -> dict[str, bool]:
    return check_overdue_windows()
