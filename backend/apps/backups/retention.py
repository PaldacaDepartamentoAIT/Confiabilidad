import logging
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from datetime import UTC, datetime

import redis
from django.conf import settings
from django.utils import timezone
from redis.exceptions import LockError

from apps.backups.models import BackupRecord
from apps.backups.storage import BackupManifest, BackupStorage, build_storage_from_settings

logger = logging.getLogger(__name__)
BACKUP_RETENTION_LOCK_KEY = "backups:backup_and_retention"


@contextmanager
def backup_and_retention_lock() -> Iterator[None]:
    """Serialize backup generation and retention purges without blocking restore checks."""
    client = redis.Redis.from_url(settings.CACHE_URL)
    lock = client.lock(
        BACKUP_RETENTION_LOCK_KEY, timeout=settings.BACKUP_LOCK_TIMEOUT_SECONDS, blocking=True
    )
    lock.acquire()
    try:
        yield
    finally:
        try:
            lock.release()
        except LockError:
            logger.warning("Backup/retention lock expired before release.")
        client.close()


def _keep_by_bucket(
    manifests: list[BackupManifest], limit: int, extract: Callable[[datetime], str]
) -> set[str]:
    seen: dict[str, str] = {}
    for item in manifests:
        if len(seen) >= limit:
            break
        seen.setdefault(
            extract(datetime.fromisoformat(item.created_at).astimezone(UTC)), item.backup_id
        )
    return set(seen.values()) if limit > 0 else set()


def select_retained_backup_ids(
    manifests: list[BackupManifest],
    *,
    verified_ids: set[str],
    failed_ids: set[str],
    daily: int,
    weekly: int,
    monthly: int,
) -> set[str]:
    """Keep GFS buckets across non-failed copies and always protect the latest verified backup."""
    ordered = sorted(manifests, key=lambda item: (item.created_at, item.backup_id), reverse=True)
    non_failed = [item for item in ordered if item.backup_id not in failed_ids]
    keep = (
        _keep_by_bucket(non_failed, daily, lambda dt: dt.strftime("%Y-%m-%d"))
        | _keep_by_bucket(
            non_failed, weekly, lambda dt: f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}"
        )
        | _keep_by_bucket(non_failed, monthly, lambda dt: dt.strftime("%Y-%m"))
    )
    latest_verified = next(
        (item.backup_id for item in ordered if item.backup_id in verified_ids), None
    )
    if latest_verified is not None:
        keep.add(latest_verified)
    elif non_failed:
        keep.add(non_failed[0].backup_id)
    return keep


def apply_retention(
    *,
    storage: BackupStorage | None = None,
    daily: int | None = None,
    weekly: int | None = None,
    monthly: int | None = None,
    use_lock: bool = True,
    record_execution: bool = True,
) -> list[str]:
    """Delete expired unverified backups while always preserving the latest verified copy."""
    if record_execution:
        from apps.backups.alerts import track_operation
        from apps.backups.models import BackupExecution

        return track_operation(
            operation=BackupExecution.Operation.RETENTION,
            condition=None,
            action=lambda: apply_retention(
                storage=storage,
                daily=daily,
                weekly=weekly,
                monthly=monthly,
                use_lock=use_lock,
                record_execution=False,
            ),
        )

    resolved_storage = storage or build_storage_from_settings()
    d = settings.BACKUP_RETENTION_DAILY if daily is None else daily
    w = settings.BACKUP_RETENTION_WEEKLY if weekly is None else weekly
    m = settings.BACKUP_RETENTION_MONTHLY if monthly is None else monthly
    lock_ctx: AbstractContextManager[None] = (
        backup_and_retention_lock() if use_lock else nullcontext()
    )
    with lock_ctx:
        manifests = resolved_storage.list_manifests()
        if not manifests:
            return []
        rows = BackupRecord.objects.filter(
            backup_id__in=[item.backup_id for item in manifests]
        ).values_list("backup_id", "verification_status")
        verified = {bid for bid, st in rows if st == BackupRecord.VerificationStatus.VERIFIED}
        failed = {bid for bid, st in rows if st == BackupRecord.VerificationStatus.FAILED}
        keep_ids = select_retained_backup_ids(
            manifests, verified_ids=verified, failed_ids=failed, daily=d, weekly=w, monthly=m
        )
        deleted: list[str] = []
        now = timezone.now()
        for item in manifests:
            if item.backup_id not in keep_ids:
                resolved_storage.delete_backup(item.backup_id)
                BackupRecord.objects.filter(backup_id=item.backup_id).update(
                    deleted_from_storage_at=now
                )
                deleted.append(item.backup_id)
        return deleted
