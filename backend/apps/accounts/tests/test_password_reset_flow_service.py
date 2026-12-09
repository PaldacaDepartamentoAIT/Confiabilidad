from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.utils import timezone

from apps.accounts import password_reset
from apps.accounts.models import PasswordResetRequest, PhantomProcess, User
from apps.accounts.tests.factories import DEFAULT_PASSWORD, make_reset_request, make_user
from apps.emails.models import OutboundEmail

pytestmark = pytest.mark.django_db

EMAIL = "ana@x.com"
GOOD_PASSWORD = "Kq7#mZ2!vR9p"


@pytest.fixture
def user() -> User:
    return make_user(email=EMAIL, name="Ana García")


def _wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_initial_status_allows_immediate_resend_for_request_and_slot(user: User) -> None:
    real = make_reset_request(EMAIL)
    slot_started = password_reset.start(email="missing@x.com")
    password_reset.resolve_password_reset(slot_started.public_id)

    real_status = password_reset.status(public_id=real.public_id)
    slot_status = password_reset.status(public_id=slot_started.public_id)

    assert real_status is not None and slot_status is not None
    assert (
        real_status.resend_in,
        real_status.resends_left,
        real_status.locked,
        real_status.expired,
    ) == (
        0,
        5,
        False,
        False,
    )
    assert (
        slot_status.resend_in,
        slot_status.resends_left,
        slot_status.locked,
        slot_status.expired,
    ) == (
        0,
        5,
        False,
        False,
    )
    assert PasswordResetRequest.objects.get(public_id=real.public_id).last_sent_at is None
    assert PhantomProcess.objects.get(public_id=slot_started.public_id).last_sent_at is None


def test_status_starts_before_resolution_and_adjusts_deadline_on_resolve(user: User) -> None:
    real_started = password_reset.start(email=EMAIL)
    slot_started = password_reset.start(email="missing@x.com")

    PhantomProcess.objects.filter(
        public_id__in=[real_started.public_id, slot_started.public_id]
    ).update(code_expires_at=timezone.now() + timedelta(minutes=14))
    before_real = password_reset.status(public_id=real_started.public_id)
    before_slot = password_reset.status(public_id=slot_started.public_id)
    assert before_real is not None and before_slot is not None
    assert (before_real.resend_in, before_real.resends_left, before_real.expired) == (0, 5, False)
    assert before_real.code_expires_in <= 14 * 60
    assert before_slot.code_expires_in <= 14 * 60

    password_reset.resolve_password_reset(real_started.public_id)
    password_reset.resolve_password_reset(slot_started.public_id)
    after_real = password_reset.status(public_id=real_started.public_id)
    after_slot = password_reset.status(public_id=slot_started.public_id)
    assert after_real is not None and after_slot is not None
    assert after_real.code_expires_in > before_real.code_expires_in
    assert after_slot.code_expires_in > before_slot.code_expires_in


def test_verify_code_reaccepts_already_validated_code_without_changing_attempts(user: User) -> None:
    started = make_reset_request(EMAIL)
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    first_validated_at = PasswordResetRequest.objects.get().code_validated_at

    assert password_reset.verify_code(public_id=started.public_id, code=_wrong(started.code)) == (
        password_reset.VerifyResult.WRONG_CODE
    )
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    stored = PasswordResetRequest.objects.get()
    assert stored.failed_attempts == 1
    assert stored.code_validated_at == first_validated_at
    # La orden de consola conserva su regla original (RF-005 de cambio-contrasena).
    assert password_reset.verify(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.ALREADY_VERIFIED
    )


def test_verify_code_locks_after_five_failures_even_when_validated(user: User) -> None:
    started = make_reset_request(EMAIL)
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    wrong = _wrong(started.code)
    for _ in range(5):
        assert password_reset.verify_code(public_id=started.public_id, code=wrong) == (
            password_reset.VerifyResult.WRONG_CODE
        )
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.LOCKED
    )
    status = password_reset.status(public_id=started.public_id)
    assert status is not None and status.locked is True


def test_resend_code_enforces_cooldown_max_resends_and_keeps_deadline(
    user: User, django_capture_on_commit_callbacks: Any
) -> None:
    started = make_reset_request(EMAIL)
    with mock.patch("celery.current_app.send_task") as send_task:
        with django_capture_on_commit_callbacks(execute=True):
            result = password_reset.resend_code(public_id=started.public_id)

    assert result == password_reset.Resent(public_id=started.public_id)
    send_task.assert_called_once_with(password_reset.REISSUE_FLOW_TASK, args=[started.public_id])
    stored = PasswordResetRequest.objects.get()
    deadline = stored.code_expires_at
    password_reset.reissue_code(started.public_id, keep_deadline=True)
    assert PasswordResetRequest.objects.get().code_expires_at == deadline
    assert password_reset.resend_code(public_id=started.public_id) == (
        password_reset.FlowResendRefusal.UNAVAILABLE
    )
    PasswordResetRequest.objects.update(
        last_sent_at=timezone.now() - timedelta(seconds=61), resend_count=5
    )
    assert password_reset.resend_code(public_id=started.public_id) == (
        password_reset.FlowResendRefusal.UNAVAILABLE
    )
    PasswordResetRequest.objects.update(resend_count=1, code_validated_at=timezone.now())
    assert password_reset.resend_code(public_id=started.public_id) == (
        password_reset.FlowResendRefusal.UNAVAILABLE
    )


def test_complete_with_code_requires_validated_code_and_preserves_it_on_weak_password(
    user: User,
) -> None:
    started = make_reset_request(EMAIL)
    assert (
        password_reset.complete_with_code(
            public_id=started.public_id, code=started.code, password=GOOD_PASSWORD
        )
        == password_reset.VerifyResult.WRONG_CODE
    )
    assert PasswordResetRequest.objects.get().failed_attempts == 1

    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    rejected = password_reset.complete_with_code(
        public_id=started.public_id, code=started.code, password="short"
    )
    assert isinstance(rejected, password_reset.PasswordRejected)
    assert "password_too_short" in rejected.codes
    assert PasswordResetRequest.objects.get().failed_attempts == 1

    completed = password_reset.complete_with_code(
        public_id=started.public_id, code=started.code, password=GOOD_PASSWORD
    )
    assert isinstance(completed, password_reset.Completed)
    user.refresh_from_db()
    assert user.check_password(GOOD_PASSWORD)
    assert not user.check_password(DEFAULT_PASSWORD)
    assert not PasswordResetRequest.objects.exists()
    assert OutboundEmail.objects.filter(kind="password_reset_done", recipient=EMAIL).count() == 1


def test_complete_with_code_works_during_grace_period_and_rejects_disabled_account(
    user: User,
) -> None:
    started = make_reset_request(EMAIL)
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    PasswordResetRequest.objects.update(code_expires_at=timezone.now() - timedelta(minutes=2))
    user.is_active = False
    user.save(update_fields=["is_active"])
    assert (
        password_reset.complete_with_code(
            public_id=started.public_id, code=started.code, password=GOOD_PASSWORD
        )
        == password_reset.VerifyResult.EXPIRED
    )

    user.is_active = True
    user.save(update_fields=["is_active"])
    assert password_reset.verify_code(public_id=started.public_id, code=_wrong(started.code)) == (
        password_reset.VerifyResult.CODE_EXPIRED
    )
    assert password_reset.verify_code(public_id=started.public_id, code=started.code) == (
        password_reset.VerifyResult.VERIFIED
    )
    assert isinstance(
        password_reset.complete_with_code(
            public_id=started.public_id, code=started.code, password=GOOD_PASSWORD
        ),
        password_reset.Completed,
    )


def test_unknown_public_id_returns_not_found_everywhere() -> None:
    assert password_reset.status(public_id="unknown") is None
    assert password_reset.verify_code(public_id="unknown", code="123456") == (
        password_reset.VerifyResult.NOT_FOUND
    )
    assert password_reset.resend_code(public_id="unknown") == (
        password_reset.FlowResendRefusal.NOT_FOUND
    )
    assert (
        password_reset.complete_with_code(
            public_id="unknown", code="123456", password=GOOD_PASSWORD
        )
        == password_reset.VerifyResult.NOT_FOUND
    )
