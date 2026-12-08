from datetime import timedelta
from unittest import mock

import pytest
from django.utils import timezone

from apps.accounts import password_reset, tasks
from apps.accounts.api.flow_views import _FlowView
from apps.accounts.models import PasswordResetRequest
from apps.accounts.tests.factories import make_reset_request, make_user

pytestmark = pytest.mark.django_db


def test_reissue_password_reset_flow_code_keeps_deadline() -> None:
    make_user(email="ana@x.com", name="Ana García")
    started = make_reset_request("ana@x.com")
    PasswordResetRequest.objects.update(last_sent_at=timezone.now() - timedelta(seconds=61))
    password_reset.resend_code(public_id=started.public_id)
    deadline = PasswordResetRequest.objects.get().code_expires_at

    tasks.reissue_password_reset_flow_code(started.public_id)

    stored = PasswordResetRequest.objects.get()
    assert stored.code_expires_at == deadline
    assert stored.code_hash != ""


def test_reissue_password_reset_flow_code_passes_keep_deadline() -> None:
    with mock.patch.object(password_reset, "reissue_code") as reissue:
        tasks.reissue_password_reset_flow_code("pid-1")

    reissue.assert_called_once_with("pid-1", keep_deadline=True)


def test_flow_view_uses_default_rate_checker() -> None:
    with mock.patch("apps.accounts.throttling.check_flow_ip") as check_ip:
        _FlowView().check_ip_limit("192.0.2.1")

    check_ip.assert_called_once_with("192.0.2.1")
