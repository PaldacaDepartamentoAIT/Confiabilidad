from unittest import mock

import pytest

from apps.observability import engine, mailer, metric_alerts, notifications
from apps.observability.models import (
    EmailFailureEvent,
    OperationalEmailRequest,
    OperationalIncident,
    OperationalRecipient,
)


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


@pytest.mark.django_db
def test_failed_alert_email_counts_without_opening_a_new_alert(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="alert:anti-recursion", kind=OperationalEmailRequest.Kind.ALERT
    )

    with (
        mock.patch("time.sleep"),
        mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")),
    ):
        result = mailer.send_operational_email(request)

    assert result is False
    event = EmailFailureEvent.objects.get()
    assert event.origin == EmailFailureEvent.Origin.ALERT

    evaluation = metric_alerts.evaluate_email_failures()
    assert evaluation == engine.HEALTHY

    outcome = notifications.notify_evaluation("email_failures", evaluation)

    assert outcome == engine.UNCHANGED
    assert not OperationalIncident.objects.filter(incident_key="email_failures").exists()
