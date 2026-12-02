from unittest import mock

import pytest
from django.core import mail

from apps.observability import engine, metric_alerts, notifications
from apps.observability.models import EmailFailureEvent, OperationalIncident, OperationalRecipient


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _notify(evaluation: str) -> str:
    return notifications.notify_evaluation("email_failures", evaluation)


def _evaluate(events: int, alert_events: int = 0) -> str:
    for _ in range(events):
        EmailFailureEvent.objects.create(
            origin=EmailFailureEvent.Origin.PURGE, error_type="OSError"
        )
    for _ in range(alert_events):
        EmailFailureEvent.objects.create(
            origin=EmailFailureEvent.Origin.ALERT, error_type="OSError"
        )
    return metric_alerts.evaluate_email_failures()


@pytest.mark.django_db
def test_alert_opens_with_three_eligible_failures(recipient: OperationalRecipient) -> None:
    evaluation = _evaluate(events=3)

    outcome = _notify(evaluation)

    assert evaluation == engine.BREACH
    assert outcome == engine.OPENED
    row = OperationalIncident.objects.get(incident_key="email_failures")
    assert row.state == OperationalIncident.State.OPEN
    assert len(mail.outbox) == 1
    assert "email_failures" in mail.outbox[0].body


@pytest.mark.django_db
def test_alert_does_not_open_with_two_failures() -> None:
    evaluation = _evaluate(events=2)

    outcome = _notify(evaluation)

    assert evaluation == engine.HEALTHY
    assert outcome == engine.UNCHANGED
    assert not OperationalIncident.objects.filter(incident_key="email_failures").exists()


@pytest.mark.django_db
def test_alert_origin_failures_count_but_do_not_alert() -> None:
    evaluation = _evaluate(events=1, alert_events=3)

    assert evaluation == engine.HEALTHY
    assert EmailFailureEvent.objects.count() == 4
    assert not OperationalIncident.objects.filter(incident_key="email_failures").exists()


def test_evaluation_is_unknown_when_the_database_fails() -> None:
    with mock.patch(
        "apps.observability.failures.email_failure_summary", side_effect=OSError("db down")
    ):
        evaluation = metric_alerts.evaluate_email_failures()

    assert evaluation == engine.UNKNOWN
