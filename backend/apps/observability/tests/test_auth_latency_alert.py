from unittest import mock

import pytest
from django.core import mail

from apps.observability import engine, metric_alerts, notifications
from apps.observability.models import OperationalIncident, OperationalRecipient


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _notify(evaluation: str) -> str:
    return notifications.notify_evaluation("auth_latency", evaluation)


def _evaluate(auth_p95: object) -> str:
    with mock.patch("apps.observability.metrics.auth_p95", return_value=auth_p95):
        return metric_alerts.evaluate_auth_latency()


@pytest.mark.django_db
def test_alert_opens_after_five_breaching_windows(recipient: OperationalRecipient) -> None:
    breaching = (20, 1.2)
    for _ in range(4):
        outcome = _notify(_evaluate(breaching))
    assert outcome == engine.UPDATED

    outcome = _notify(_evaluate(breaching))

    assert outcome == engine.OPENED
    row = OperationalIncident.objects.get(incident_key="auth_latency")
    assert row.state == OperationalIncident.State.OPEN
    assert row.breach_streak == 5
    assert len(mail.outbox) == 1
    assert "auth_latency" in mail.outbox[0].body


@pytest.mark.django_db
def test_alert_requires_five_consecutive_windows() -> None:
    for _ in range(4):
        _notify(_evaluate((20, 1.2)))
    _notify(_evaluate((20, 0.9)))

    outcome = _notify(_evaluate((20, 1.2)))

    assert outcome == engine.UPDATED
    assert not OperationalIncident.objects.filter(
        incident_key="auth_latency", state=OperationalIncident.State.OPEN
    ).exists()


@pytest.mark.django_db
def test_alert_ignores_windows_below_minimum_samples() -> None:
    evaluation = _evaluate((9, 2.0))

    assert evaluation == engine.UNKNOWN
    for _ in range(5):
        outcome = _notify(_evaluate((9, 2.0)))
    # Una ventana sin muestra mínima ni siquiera inicia un ciclo.
    assert outcome == engine.UNCHANGED
    assert not OperationalIncident.objects.filter(incident_key="auth_latency").exists()


def test_evaluation_is_healthy_at_or_below_one_second() -> None:
    assert _evaluate((20, 1.0)) == engine.HEALTHY
    assert _evaluate((100, 0.5)) == engine.HEALTHY


def test_evaluation_is_unknown_when_redis_fails() -> None:
    with mock.patch("apps.observability.metrics.auth_p95", side_effect=OSError("down")):
        evaluation = metric_alerts.evaluate_auth_latency()

    assert evaluation == engine.UNKNOWN
