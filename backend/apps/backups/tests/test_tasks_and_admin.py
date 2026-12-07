from unittest.mock import MagicMock, patch

import pytest
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import RequestFactory
from django.utils import timezone

from apps.backups.admin import (
    AlertStateFilter,
    BackupAlertAdmin,
    BackupExecutionAdmin,
    BackupRecordAdmin,
    VerifiedRecoveryFilter,
)
from apps.backups.models import BackupAlert, BackupExecution, BackupRecord
from apps.backups.tasks import (
    check_backup_windows,
    run_scheduled_backup,
    run_scheduled_restore_verification,
)

pytestmark = pytest.mark.django_db


def test_celery_tasks_delegate_to_backup_services() -> None:
    with patch(
        "apps.backups.tasks.create_backup", return_value=MagicMock(backup_id="bkp-1")
    ) as mock_bkp:
        assert run_scheduled_backup() == "bkp-1"
    mock_bkp.assert_called_once_with()

    with patch(
        "apps.backups.tasks.run_restore_verification", return_value=MagicMock(backup_id="bkp-2")
    ) as mock_ver:
        assert run_scheduled_restore_verification() == "bkp-2"
    mock_ver.assert_called_once_with()

    with patch(
        "apps.backups.tasks.check_overdue_windows",
        return_value={"rpo_overdue": False, "restore_verify_overdue": False},
    ) as mock_win:
        assert check_backup_windows() == {"rpo_overdue": False, "restore_verify_overdue": False}
    mock_win.assert_called_once_with()


def test_backup_admins_are_read_only_and_distinguish_verified_coverage() -> None:
    now = timezone.now()
    ver = BackupRecord.objects.create(
        backup_id="bkp-ver",
        created_at=now,
        size_bytes=10,
        sha256="a" * 64,
        key_id="k1",
        storage_location="/a",
        verification_status=BackupRecord.VerificationStatus.VERIFIED,
        last_verified_at=now,
    )
    pend = BackupRecord.objects.create(
        backup_id="bkp-pend",
        created_at=now,
        size_bytes=10,
        sha256="b" * 64,
        key_id="k1",
        storage_location="/b",
        verification_status=BackupRecord.VerificationStatus.PENDING_VERIFICATION,
    )
    purged = BackupRecord.objects.create(
        backup_id="bkp-purged",
        created_at=now,
        size_bytes=10,
        sha256="c" * 64,
        key_id="k1",
        storage_location="/c",
        verification_status=BackupRecord.VerificationStatus.VERIFIED,
        last_verified_at=now,
        deleted_from_storage_at=now,
    )
    open_alert = BackupAlert.objects.create(
        condition=BackupAlert.Condition.BACKUP_EXECUTION, error_summary="boom"
    )
    BackupAlert.objects.create(
        condition=BackupAlert.Condition.RPO_OVERDUE, error_summary="old", resolved_at=now
    )

    staff = get_user_model().objects.create_user(
        "ops@x.com", "Ops-Pass1!", name="Ops", birthdate="1990-01-01", country="ES", is_staff=True
    )
    perms = Permission.objects.filter(
        content_type__app_label="backups",
        codename__in=["view_backuprecord", "view_backupexecution", "view_backupalert"],
    )
    staff.user_permissions.add(*perms)
    req = RequestFactory().get("/admin/backups/")
    req.user = staff

    site = AdminSite()
    rec_admin = BackupRecordAdmin(BackupRecord, site)
    exec_admin = BackupExecutionAdmin(BackupExecution, site)
    alert_admin = BackupAlertAdmin(BackupAlert, site)

    for adm in (rec_admin, exec_admin, alert_admin):
        assert adm.has_view_permission(req) is True
        assert adm.has_add_permission(req) is False
        assert adm.has_change_permission(req) is False
        assert adm.has_delete_permission(req) is False

    assert rec_admin.verified_for_recovery(ver) is True
    assert rec_admin.verified_for_recovery(pend) is False
    assert rec_admin.verified_for_recovery(purged) is False
    assert alert_admin.open_state(open_alert) is True

    cov_yes = VerifiedRecoveryFilter(
        req, {"verified_for_recovery": ["yes"]}, BackupRecord, rec_admin
    )
    assert list(cov_yes.queryset(req, BackupRecord.objects.all())) == [ver]
    cov_no = VerifiedRecoveryFilter(req, {"verified_for_recovery": ["no"]}, BackupRecord, rec_admin)
    assert set(cov_no.queryset(req, BackupRecord.objects.all())) == {pend, purged}

    open_flt = AlertStateFilter(req, {"state": ["open"]}, BackupAlert, alert_admin)
    assert list(open_flt.queryset(req, BackupAlert.objects.all())) == [open_alert]
