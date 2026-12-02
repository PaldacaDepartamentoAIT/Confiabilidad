from unittest import mock

import pytest
from django.core import mail

from apps.observability import engine, metric_alerts, notifications
from apps.observability.models import OperationalIncident, OperationalRecipient


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _notify(evaluation: str) -> str:
    return notifications.notify_evaluation("api_error_rate", evaluation)


def _evaluate(error_rate: object) -> str:
    with mock.patch("apps.observability.metrics.error_rate", return_value=error_rate):
        return metric_alerts.evaluate_api_error_rate()


@pytest.mark.django_db
def test_alert_opens_after_five_breaching_windows(recipient: OperationalRecipient) -> None:
    breaching = (100, 6, 0.06)
    for _ in range(4):
        outcome = _notify(_evaluate(breaching))
    assert outcome == engine.UPDATED

    outcome = _notify(_evaluate(breaching))

    assert outcome == engine.OPENED
    row = OperationalIncident.objects.get(incident_key="api_error_rate")
    assert row.state == OperationalIncident.State.OPEN
    assert row.breach_streak == 5
    assert len(mail.outbox) == 1
    assert "api_error_rate" in mail.outbox[0].body


@pytest.mark.django_db
def test_alert_requires_five_consecutive_windows() -> None:
    for _ in range(4):
        _notify(_evaluate((100, 6, 0.06)))
    _notify(_evaluate((100, 0, 0.0)))

    outcome = _notify(_evaluate((100, 6, 0.06)))

    assert outcome == engine.UPDATED
    assert not OperationalIncident.objects.filter(
        incident_key="api_error_rate", state=OperationalIncident.State.OPEN
    ).exists()


@pytest.mark.django_db
def test_alert_ignores_windows_below_minimum_requests() -> None:
    evaluation = _evaluate((19, 10, 0.5))

    assert evaluation == engine.UNKNOWN
    for _ in range(5):
        outcome = _notify(_evaluate((19, 10, 0.5)))
    # Una ventana sin muestra mínima ni siquiera inicia un ciclo.
    assert outcome == engine.UNCHANGED
    assert not OperationalIncident.objects.filter(incident_key="api_error_rate").exists()


def test_evaluation_is_healthy_at_or_below_threshold() -> None:
    assert _evaluate((100, 5, 0.05)) == engine.HEALTHY
    assert _evaluate((100, 0, 0.0)) == engine.HEALTHY


def test_evaluation_is_unknown_when_redis_fails() -> None:
    with mock.patch("apps.observability.metrics.error_rate", side_effect=OSError("down")):
        evaluation = metric_alerts.evaluate_api_error_rate()

    assert evaluation == engine.UNKNOWN
