from datetime import timedelta
from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from apps.accounts import password_reset, tasks
from apps.accounts.models import PasswordResetRequest, PendingRegistration, PhantomProcess
from apps.accounts.tests.factories import make_pending, make_reset_request, make_user

pytestmark = pytest.mark.django_db


def test_purge_stale_deletes_requests_and_slots_older_than_purge_after() -> None:
    make_user(email="ana@x.com")
    stale_req = make_reset_request("ana@x.com")
    stale_slot = password_reset.start(email="missing@x.com")
    password_reset.resolve_password_reset(stale_slot.public_id)
    fresh_slot = password_reset.start(email="fresh@x.com")
    password_reset.resolve_password_reset(fresh_slot.public_id)
    reg = make_pending("reg@x.com")

    cutoff = timezone.now() - timedelta(hours=24, minutes=1)
    PasswordResetRequest.objects.filter(public_id=stale_req.public_id).update(
        code_expires_at=cutoff
    )
    PhantomProcess.objects.filter(public_id=stale_slot.public_id).update(code_expires_at=cutoff)
    PendingRegistration.objects.filter(public_id=reg.public_id).update(code_expires_at=cutoff)

    deleted = password_reset.purge_stale()

    assert deleted == 2
    assert not PasswordResetRequest.objects.filter(public_id=stale_req.public_id).exists()
    assert not PhantomProcess.objects.filter(public_id=stale_slot.public_id).exists()
    assert PhantomProcess.objects.filter(public_id=fresh_slot.public_id).exists()
    assert PendingRegistration.objects.filter(public_id=reg.public_id).exists()


def test_purge_stale_respects_configured_purge_after_hours() -> None:
    make_user(email="ana@x.com")
    started = make_reset_request("ana@x.com")
    PasswordResetRequest.objects.filter(public_id=started.public_id).update(
        code_expires_at=timezone.now() - timedelta(hours=2)
    )

    with override_settings(REGISTRATION_PURGE_AFTER_HOURS=1):
        assert password_reset.purge_stale() == 1


def test_purge_stale_task_delegates_to_password_reset_purge_stale() -> None:
    with mock.patch.object(password_reset, "purge_stale", return_value=4) as purge:
        assert tasks.purge_stale_password_resets() == 4

    purge.assert_called_once_with()
