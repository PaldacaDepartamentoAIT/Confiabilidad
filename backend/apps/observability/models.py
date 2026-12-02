import uuid
from datetime import datetime
from typing import Any, ClassVar

from django.db import models
from django.utils.translation import gettext_lazy as _


class OperationalRecipient(models.Model):
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["email"]

    def __str__(self) -> str:
        return self.email

    def save(self, *args: Any, **kwargs: Any) -> None:
        self.email = self.email.strip().lower()
        super().save(*args, **kwargs)


class OperationalEmailRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        SENT = "sent", _("Sent")
        FAILED = "failed", _("Failed")

    class Kind(models.TextChoices):
        TEST = "test", _("Test")
        ALERT = "alert", _("Alert")
        RECOVERY = "recovery", _("Recovery")
        MAINTENANCE = "maintenance", _("Maintenance")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dedup_key = models.CharField(max_length=200, unique=True)
    kind = models.CharField(max_length=20, choices=Kind.choices)
    payload = models.JSONField(default=dict)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.kind}:{self.dedup_key}"


class HealthCheckResult(models.Model):
    class DependencyStatus(models.TextChoices):
        UP = "up", _("Up")
        DOWN = "down", _("Down")
        UNKNOWN = "unknown", _("Unknown")

    slot = models.DateTimeField(unique=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    available = models.BooleanField(default=False)
    database_status = models.CharField(
        max_length=7, choices=DependencyStatus.choices, default=DependencyStatus.UNKNOWN
    )
    cache_status = models.CharField(
        max_length=7, choices=DependencyStatus.choices, default=DependencyStatus.UNKNOWN
    )
    queue_status = models.CharField(
        max_length=7, choices=DependencyStatus.choices, default=DependencyStatus.UNKNOWN
    )
    failure_kind = models.CharField(max_length=20, blank=True, default="")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["slot"]

    def __str__(self) -> str:
        return f"{self.slot} available={self.available}"


class MaintenanceWindow(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "scheduled", _("Scheduled")
        ACTIVE = "active", _("Active")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    time_zone = models.CharField(max_length=63)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SCHEDULED)
    announced_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["start_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=models.Q(end_at__gt=models.F("start_at")),
                name="maintenance_end_after_start",
            ),
            models.UniqueConstraint(
                fields=["status"],
                condition=models.Q(status="scheduled"),
                name="maintenance_single_scheduled",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_status_display()} {self.start_at}..{self.end_at}"

    def covers(self, moment: datetime) -> bool:
        return self.start_at <= moment < self.end_at


class OperationalIncident(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", _("Pending")
        OPEN = "open", _("Open")
        CLOSED = "closed", _("Closed")

    class Category(models.TextChoices):
        DEPENDENCY = "dependency", _("Dependency")
        METRIC = "metric", _("Metric")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    incident_key = models.CharField(max_length=30)
    category = models.CharField(max_length=11, choices=Category.choices)
    state = models.CharField(max_length=8, choices=State.choices, default=State.PENDING)
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    breach_streak = models.PositiveIntegerField(default=0)
    healthy_streak = models.PositiveIntegerField(default=0)
    last_value = models.JSONField(null=True, blank=True)
    alerted_at = models.DateTimeField(null=True, blank=True)
    recovery_notified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["-created_at"]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                fields=["incident_key"],
                condition=models.Q(state="open"),
                name="incident_single_open_per_key",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.incident_key}:{self.state}"


class EmailFailureEvent(models.Model):
    class Origin(models.TextChoices):
        ACCOUNT = "account", _("Account")
        PURGE = "purge", _("Purge")
        ALERT = "alert", _("Alert")
        RECOVERY = "recovery", _("Recovery")
        MAINTENANCE = "maintenance", _("Maintenance")

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    failed_at = models.DateTimeField(auto_now_add=True)
    origin = models.CharField(max_length=11, choices=Origin.choices)
    error_type = models.CharField(max_length=63)

    class Meta:
        ordering: ClassVar[list[str]] = ["-failed_at"]
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["failed_at"], name="email_failure_failed_at"),
        ]

    def __str__(self) -> str:
        return f"{self.origin}:{self.error_type}"
