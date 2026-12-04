from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class BackupRecord(models.Model):
    class VerificationStatus(models.TextChoices):
        PENDING_VERIFICATION = "pending_verification", _("Pending verification")
        VERIFIED = "verified", _("Verified by restore")
        FAILED = "failed", _("Failed")

    backup_id = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(db_index=True)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64)
    key_id = models.CharField(max_length=64)
    storage_location = models.CharField(max_length=512)
    verification_status = models.CharField(
        max_length=32,
        choices=VerificationStatus.choices,
        default=VerificationStatus.PENDING_VERIFICATION,
        db_index=True,
    )
    last_verified_at = models.DateTimeField(null=True, blank=True)
    deleted_from_storage_at = models.DateTimeField(null=True, blank=True, db_index=True)
    error_summary = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.backup_id} ({self.verification_status})"

    @property
    def is_verified(self) -> bool:
        return bool(self.verification_status == self.VerificationStatus.VERIFIED)


class BackupExecution(models.Model):
    class Operation(models.TextChoices):
        BACKUP = "backup", _("Backup")
        RESTORE_VERIFY = "restore_verify", _("Restore verification")
        RETENTION = "retention", _("Retention cleanup")

    class Status(models.TextChoices):
        SUCCESS = "success", _("Success")
        FAILURE = "failure", _("Failure")

    operation = models.CharField(max_length=32, unique=True, choices=Operation.choices)
    started_at = models.DateTimeField()
    finished_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices)
    backup_id = models.CharField(max_length=64, blank=True, default="")
    error_summary = models.CharField(max_length=500, blank=True, default="")

    class Meta:
        ordering = ["operation"]

    def __str__(self) -> str:
        return f"{self.operation}: {self.status}"


class BackupAlert(models.Model):
    class Condition(models.TextChoices):
        BACKUP_EXECUTION = "backup_execution", _("Backup execution")
        RESTORE_VERIFY_EXECUTION = "restore_verify_execution", _("Restore verification execution")
        RPO_OVERDUE = "rpo_overdue", _("RPO window overdue")
        RESTORE_VERIFY_OVERDUE = "restore_verify_overdue", _("Restore verification overdue")

    condition = models.CharField(max_length=32, choices=Condition.choices, db_index=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    error_summary = models.CharField(max_length=500)
    resolved_at = models.DateTimeField(null=True, blank=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        state = "open" if self.is_open else "resolved"
        return f"{self.condition} ({state})"

    @property
    def is_open(self) -> bool:
        return self.resolved_at is None
