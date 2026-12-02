import smtplib
from typing import Any
from unittest import mock

import pytest

from apps.emails import delivery
from apps.emails.models import OutboundEmail
from apps.emails.tests.backends import FAKE_BACKEND, FakeBackend
from apps.observability.models import EmailFailureEvent

pytestmark = pytest.mark.django_db


def _pending() -> OutboundEmail:
    return OutboundEmail.objects.create(
        kind="password_changed", locale="es", recipient="ana@example.com", context={"name": "Ana"}
    )


def test_final_failure_records_a_metric_event(settings: Any) -> None:
    settings.EMAIL_BACKEND = FAKE_BACKEND
    settings.DEFAULT_FROM_EMAIL = "no-responder@notificaciones.ejemplo.com"
    email = _pending()
    FakeBackend.reset(smtplib.SMTPRecipientsRefused({"ana@example.com": (550, b"No such user")}))

    with mock.patch("apps.emails.delivery.rendering.compose", return_value=("A", "B")):
        delivery.deliver(email.pk)

    failed = OutboundEmail.objects.get(pk=email.pk)
    assert failed.status == OutboundEmail.Status.FAILED
    event = EmailFailureEvent.objects.get()
    assert event.origin == EmailFailureEvent.Origin.ACCOUNT
    assert event.error_type == "SMTPRecipientsRefused"


def test_temporary_retry_records_no_metric_event(settings: Any) -> None:
    settings.EMAIL_BACKEND = FAKE_BACKEND
    settings.DEFAULT_FROM_EMAIL = "no-responder@notificaciones.ejemplo.com"
    email = _pending()
    FakeBackend.reset(TimeoutError("slow"))

    with mock.patch("apps.emails.delivery.rendering.compose", return_value=("A", "B")):
        delivery.deliver(email.pk)

    pending = OutboundEmail.objects.get(pk=email.pk)
    assert pending.status == OutboundEmail.Status.PENDING
    assert EmailFailureEvent.objects.count() == 0
