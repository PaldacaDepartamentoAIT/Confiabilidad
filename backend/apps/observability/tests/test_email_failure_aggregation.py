from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.utils import timezone

from apps.core import maintenance
from apps.core.models import MaintenanceTaskName
from apps.observability import failures, mailer
from apps.observability.models import (
    EmailFailureEvent,
    OperationalEmailRequest,
    OperationalRecipient,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def test_summary_includes_purge_and_operational_events() -> None:
    failures.record_failure(EmailFailureEvent.Origin.PURGE, "OSError")
    failures.record_failure(EmailFailureEvent.Origin.ALERT, "TimeoutError")
    failures.record_failure(EmailFailureEvent.Origin.RECOVERY, "TimeoutError")

    total, by_origin = failures.email_failure_summary()

    assert total == 3
    assert by_origin == {"purge": 1, "alert": 1, "recovery": 1}


def test_summary_excludes_events_outside_the_window() -> None:
    event = EmailFailureEvent.objects.create(
        origin=EmailFailureEvent.Origin.PURGE, error_type="OSError"
    )
    EmailFailureEvent.objects.filter(pk=event.pk).update(
        failed_at=timezone.now() - timedelta(minutes=6)
    )

    total, by_origin = failures.email_failure_summary()

    assert total == 0
    assert by_origin == {}


def test_failed_operational_email_records_its_origin(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="alert:f1", kind=OperationalEmailRequest.Kind.ALERT
    )
    with (
        mock.patch("time.sleep"),
        mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")),
    ):
        mailer.send_operational_email(request)

    event = EmailFailureEvent.objects.get()
    assert event.origin == EmailFailureEvent.Origin.ALERT
    assert event.error_type == "OSError"


def test_failed_operational_test_email_records_nothing(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:f2", kind=OperationalEmailRequest.Kind.TEST
    )
    with (
        mock.patch("time.sleep"),
        mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")),
    ):
        mailer.send_operational_email(request)

    assert EmailFailureEvent.objects.count() == 0


def test_failed_purge_alert_records_purge_origin(settings: Any) -> None:
    settings.MAINTENANCE_ALERT_EMAILS = ["ops@example.com"]
    with mock.patch("apps.core.maintenance.EmailMessage.send", side_effect=OSError("smtp down")):
        maintenance._send_alert_email(
            MaintenanceTaskName.PURGE_STALE_REGISTRATIONS, timezone.now(), "boom"
        )

    event = EmailFailureEvent.objects.get()
    assert event.origin == EmailFailureEvent.Origin.PURGE
    assert event.error_type == "OSError"
