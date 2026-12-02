import pytest
from django.core import mail

from apps.observability import engine, notifications
from apps.observability.models import (
    OperationalEmailRequest,
    OperationalIncident,
    OperationalRecipient,
)


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _row(incident_key: str) -> OperationalIncident:
    row = OperationalIncident.objects.filter(incident_key=incident_key).first()
    assert row is not None
    return row


@pytest.mark.django_db
def test_incident_opening_sends_alert_email(recipient: OperationalRecipient) -> None:
    outcome = notifications.notify_evaluation("database", engine.BREACH)

    row = _row("database")
    assert outcome == engine.OPENED
    assert row.state == OperationalIncident.State.OPEN
    assert row.alerted_at is not None
    assert len(mail.outbox) == 1
    assert "alert" in mail.outbox[0].subject.lower()
    assert mail.outbox[0].to == ["ops@example.com"]


@pytest.mark.django_db
def test_incident_stays_open_without_duplicate_emails(recipient: OperationalRecipient) -> None:
    notifications.notify_evaluation("database", engine.BREACH)
    notifications.notify_evaluation("database", engine.BREACH)
    notifications.notify_evaluation("database", engine.BREACH)

    assert len(mail.outbox) == 1
    assert (
        OperationalEmailRequest.objects.filter(kind=OperationalEmailRequest.Kind.ALERT).count() == 1
    )


@pytest.mark.django_db
def test_incident_close_sends_recovery_email(recipient: OperationalRecipient) -> None:
    notifications.notify_evaluation("database", engine.BREACH)
    notifications.notify_evaluation("database", engine.HEALTHY)
    notifications.notify_evaluation("database", engine.HEALTHY)
    outcome = notifications.notify_evaluation("database", engine.HEALTHY)

    row = _row("database")
    assert outcome == engine.CLOSED
    assert row.state == OperationalIncident.State.CLOSED
    assert row.recovery_notified_at is not None
    assert len(mail.outbox) == 2
    assert "recovery" in mail.outbox[1].subject.lower()


@pytest.mark.django_db
def test_incident_reopen_sends_a_new_alert(recipient: OperationalRecipient) -> None:
    notifications.notify_evaluation("database", engine.BREACH)
    notifications.notify_evaluation("database", engine.HEALTHY)
    notifications.notify_evaluation("database", engine.HEALTHY)
    notifications.notify_evaluation("database", engine.HEALTHY)

    outcome = notifications.notify_evaluation("database", engine.BREACH)

    assert outcome == engine.OPENED
    assert len(mail.outbox) == 3
    assert (
        OperationalEmailRequest.objects.filter(kind=OperationalEmailRequest.Kind.ALERT).count() == 2
    )
