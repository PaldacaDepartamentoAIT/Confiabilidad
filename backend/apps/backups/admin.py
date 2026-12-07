from typing import Any

from django.contrib import admin
from django.http import HttpRequest
from django.utils.translation import gettext_lazy as _

from apps.backups.models import BackupAlert, BackupExecution, BackupRecord


class _ReadOnlyBackupAdmin(admin.ModelAdmin):  # type: ignore[type-arg]
    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False

    def has_delete_permission(self, request: HttpRequest, obj: Any = None) -> bool:
        return False


class VerifiedRecoveryFilter(admin.SimpleListFilter):
    title = _("verified for recovery")
    parameter_name = "verified_for_recovery"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [
            ("yes", str(_("Yes (verified & present)"))),
            ("no", str(_("No (unverified or purged)"))),
        ]

    def queryset(self, request: HttpRequest, queryset: Any) -> Any:
        if self.value() == "yes":
            return queryset.filter(
                verification_status=BackupRecord.VerificationStatus.VERIFIED,
                deleted_from_storage_at__isnull=True,
            )
        if self.value() == "no":
            return queryset.exclude(
                verification_status=BackupRecord.VerificationStatus.VERIFIED,
                deleted_from_storage_at__isnull=True,
            )
        return queryset


class AlertStateFilter(admin.SimpleListFilter):
    title = _("state")
    parameter_name = "state"

    def lookups(self, request: HttpRequest, model_admin: Any) -> list[tuple[str, str]]:
        return [("open", str(_("Open"))), ("resolved", str(_("Resolved")))]

    def queryset(self, request: HttpRequest, queryset: Any) -> Any:
        if self.value() == "open":
            return queryset.filter(resolved_at__isnull=True)
        if self.value() == "resolved":
            return queryset.filter(resolved_at__isnull=False)
        return queryset


@admin.register(BackupRecord)
class BackupRecordAdmin(_ReadOnlyBackupAdmin):
    list_display = (
        "backup_id",
        "created_at",
        "verification_status",
        "verified_for_recovery",
        "last_verified_at",
        "size_bytes",
        "key_id",
        "deleted_from_storage_at",
    )
    list_filter = (VerifiedRecoveryFilter, "verification_status", "key_id")
    search_fields = ("backup_id", "sha256", "key_id")
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    @admin.display(boolean=True, description=_("Verified for recovery"))
    def verified_for_recovery(self, obj: BackupRecord) -> bool:
        return bool(obj.is_verified and obj.deleted_from_storage_at is None)


@admin.register(BackupExecution)
class BackupExecutionAdmin(_ReadOnlyBackupAdmin):
    list_display = ("operation", "status", "started_at", "finished_at", "backup_id")
    list_filter = ("operation", "status")
    search_fields = ("backup_id", "error_summary")
    ordering = ("operation",)


@admin.register(BackupAlert)
class BackupAlertAdmin(_ReadOnlyBackupAdmin):
    list_display = ("condition", "open_state", "created_at", "resolved_at", "error_summary")
    list_filter = (AlertStateFilter, "condition")
    search_fields = ("error_summary",)
    ordering = ("-created_at",)
    date_hierarchy = "created_at"

    @admin.display(boolean=True, description=_("Open"))
    def open_state(self, obj: BackupAlert) -> bool:
        return bool(obj.is_open)
