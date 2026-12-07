import logging
import re
from collections.abc import Callable
from datetime import datetime

from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from apps.backups.models import BackupAlert, BackupExecution, BackupRecord
from apps.core.maintenance import MAX_ERROR_SUMMARY_LENGTH, summarize_error

logger = logging.getLogger(__name__)
_URL_PASSWORD_RE = re.compile(r"(postgres(?:ql)?://[^:/@\s]+):[^@\s]+@")


def sanitize_error(exc: BaseException) -> str:
    """Summarize an exception without exposing embedded database passwords."""
    cleaned = _URL_PASSWORD_RE.sub(r"\1:***@", summarize_error(exc, MAX_ERROR_SUMMARY_LENGTH))
    if len(cleaned) <= MAX_ERROR_SUMMARY_LENGTH:
        return cleaned
    return f"{cleaned[: MAX_ERROR_SUMMARY_LENGTH - 3]}..."


def _send_alert_email(
    condition: BackupAlert.Condition, occurred_at: datetime, summary: str
) -> None:
    recipients = [addr.strip() for addr in settings.BACKUP_ALERT_EMAILS if addr.strip()]
    if not recipients:
        return
    subject = f"[Backup Alert] {condition.value}"
    body = f"Condition: {condition.value}\nTime: {occurred_at.isoformat()}\nError: {summary}\n"
    try:
        EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, recipients).send()
    except Exception:
        logger.exception("Failed to send backup alert email for %s.", condition)


def _persist_alert_and_notify(
    condition: BackupAlert.Condition, occurred_at: datetime, summary: str
) -> None:
    """Persist an alert and notify externally only when no open alert already exists."""
    had_open = BackupAlert.objects.filter(condition=condition, resolved_at__isnull=True).exists()
    BackupAlert.objects.create(condition=condition, created_at=occurred_at, error_summary=summary)
    if not had_open:
        _send_alert_email(condition, occurred_at, summary)


def _write_execution(
    *,
    operation: BackupExecution.Operation,
    started_at: datetime,
    finished_at: datetime,
    status: BackupExecution.Status,
    backup_id: str,
    error_summary: str,
) -> None:
    BackupExecution.objects.update_or_create(
        operation=operation,
        defaults={
            "started_at": started_at,
            "finished_at": finished_at,
            "status": status,
            "backup_id": backup_id,
            "error_summary": error_summary,
        },
    )


def record_operation_success(
    *,
    operation: BackupExecution.Operation,
    condition: BackupAlert.Condition | None,
    started_at: datetime,
    backup_id: str = "",
) -> None:
    finished_at = timezone.now()
    _write_execution(
        operation=operation,
        started_at=started_at,
        finished_at=finished_at,
        status=BackupExecution.Status.SUCCESS,
        backup_id=backup_id,
        error_summary="",
    )
    conditions: list[BackupAlert.Condition] = [condition] if condition is not None else []
    if operation == BackupExecution.Operation.BACKUP:
        conditions.append(BackupAlert.Condition.RPO_OVERDUE)
    elif operation == BackupExecution.Operation.RESTORE_VERIFY:
        conditions.append(BackupAlert.Condition.RESTORE_VERIFY_OVERDUE)
    if conditions:
        BackupAlert.objects.filter(condition__in=conditions, resolved_at__isnull=True).update(
            resolved_at=finished_at
        )


def record_operation_failure(
    *,
    operation: BackupExecution.Operation,
    condition: BackupAlert.Condition,
    started_at: datetime,
    exc: BaseException,
    backup_id: str = "",
) -> None:
    finished_at = timezone.now()
    summary = sanitize_error(exc)
    logger.exception("Backup operation %s failed.", operation)
    try:
        _write_execution(
            operation=operation,
            started_at=started_at,
            finished_at=finished_at,
            status=BackupExecution.Status.FAILURE,
            backup_id=backup_id,
            error_summary=summary,
        )
        _persist_alert_and_notify(condition, finished_at, summary)
    except Exception:
        logger.exception("Failed to persist backup failure state for %s.", operation)


def track_operation[T](
    *,
    operation: BackupExecution.Operation,
    condition: BackupAlert.Condition | None,
    action: Callable[[], T],
    backup_id_getter: Callable[[T], str] | None = None,
) -> T:
    started_at = timezone.now()
    try:
        result = action()
    except Exception as exc:
        record_operation_failure(
            operation=operation,
            condition=condition or BackupAlert.Condition.BACKUP_EXECUTION,
            started_at=started_at,
            exc=exc,
        )
        raise
    bid = backup_id_getter(result) if backup_id_getter is not None else ""
    record_operation_success(
        operation=operation, condition=condition, started_at=started_at, backup_id=bid
    )
    return result


def _evaluate_deadline(
    condition: BackupAlert.Condition,
    last_success_at: datetime | None,
    limit_seconds: float,
    current: datetime,
    summary: str,
) -> bool:
    overdue = last_success_at is None or (current - last_success_at).total_seconds() > limit_seconds
    if overdue:
        logger.error("Backup window overdue for %s: %s", condition.value, summary)
        _persist_alert_and_notify(condition, current, summary)
    else:
        BackupAlert.objects.filter(condition=condition, resolved_at__isnull=True).update(
            resolved_at=current
        )
    return overdue


def check_overdue_windows(*, now: datetime | None = None) -> dict[str, bool]:
    """Evaluate RPO and periodic restore verification deadlines including grace margins."""
    current = now or timezone.now()
    last_exec = BackupExecution.objects.filter(
        operation=BackupExecution.Operation.BACKUP, status=BackupExecution.Status.SUCCESS
    ).first()
    last_record = (
        BackupRecord.objects.filter(deleted_from_storage_at__isnull=True)
        .exclude(verification_status=BackupRecord.VerificationStatus.FAILED)
        .order_by("-created_at")
        .first()
    )
    last_backup_at = max(
        (
            ts
            for ts in (
                last_exec.finished_at if last_exec else None,
                last_record.created_at if last_record else None,
            )
            if ts is not None
        ),
        default=None,
    )
    last_verified = (
        BackupRecord.objects.filter(
            verification_status=BackupRecord.VerificationStatus.VERIFIED,
            last_verified_at__isnull=False,
        )
        .order_by("-last_verified_at")
        .first()
    )
    return {
        "rpo_overdue": _evaluate_deadline(
            BackupAlert.Condition.RPO_OVERDUE,
            last_backup_at,
            settings.BACKUP_SCHEDULE_INTERVAL_SECONDS + settings.BACKUP_RPO_GRACE_SECONDS,
            current,
            "No successful backup recorded within configured RPO window.",
        ),
        "restore_verify_overdue": _evaluate_deadline(
            BackupAlert.Condition.RESTORE_VERIFY_OVERDUE,
            last_verified.last_verified_at if last_verified else None,
            settings.BACKUP_RESTORE_TEST_INTERVAL_SECONDS
            + settings.BACKUP_RESTORE_TEST_GRACE_SECONDS,
            current,
            "No successful restore verification recorded within configured window.",
        ),
    }
