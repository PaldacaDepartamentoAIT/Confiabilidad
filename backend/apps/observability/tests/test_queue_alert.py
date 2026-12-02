from unittest import mock

import pytest
from django.core import mail

from apps.observability import engine, metric_alerts, notifications
from apps.observability.models import OperationalIncident, OperationalRecipient


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _evaluate(count: int) -> str:
    with mock.patch("apps.observability.inventory.unfinished_count", return_value=count):
        return metric_alerts.evaluate_task_backlog()


def _notify(evaluation: str) -> str:
    return notifications.notify_evaluation("task_backlog", evaluation)


@pytest.mark.django_db
def test_alert_opens_after_ten_evaluations_over_one_hundred(
    recipient: OperationalRecipient,
) -> None:
    for _ in range(9):
        outcome = _notify(_evaluate(101))
    assert outcome == engine.UPDATED

    outcome = _notify(_evaluate(101))

    assert outcome == engine.OPENED
    row = OperationalIncident.objects.get(incident_key="task_backlog")
    assert row.state == OperationalIncident.State.OPEN
    assert row.breach_streak == 10
    assert len(mail.outbox) == 1
    assert "task_backlog" in mail.outbox[0].body


@pytest.mark.django_db
def test_alert_requires_ten_consecutive_evaluations() -> None:
    for _ in range(9):
        _notify(_evaluate(101))
    _notify(_evaluate(100))

    outcome = _notify(_evaluate(101))

    assert outcome == engine.UPDATED
    assert not OperationalIncident.objects.filter(
        incident_key="task_backlog", state=OperationalIncident.State.OPEN
    ).exists()


@pytest.mark.django_db
def test_backlog_recovers_after_three_healthy_evaluations(
    recipient: OperationalRecipient,
) -> None:
    for _ in range(10):
        _notify(_evaluate(150))

    assert _notify(_evaluate(80)) == engine.UPDATED
    assert _notify(_evaluate(80)) == engine.UPDATED
    assert _notify(_evaluate(80)) == engine.CLOSED

    row = OperationalIncident.objects.get(incident_key="task_backlog")
    assert row.state == OperationalIncident.State.CLOSED
    assert len(mail.outbox) == 2
    assert "recovery" in mail.outbox[1].subject.lower()


def test_evaluation_is_unknown_when_redis_fails() -> None:
    with mock.patch("apps.observability.inventory.unfinished_count", side_effect=OSError("down")):
        evaluation = metric_alerts.evaluate_task_backlog()

    assert evaluation == engine.UNKNOWN
