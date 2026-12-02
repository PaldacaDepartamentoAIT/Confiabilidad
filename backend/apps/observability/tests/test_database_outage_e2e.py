import json
from unittest import mock

import pytest
from django.conf import settings
from django.core import mail
from django.http import HttpRequest, JsonResponse
from django.test import RequestFactory

from apps.observability import engine, mailer, monitor
from apps.observability.api import status_view
from apps.observability.journal import Journal
from apps.observability.management.commands import observability_monitor
from apps.observability.models import HealthCheckResult, OperationalIncident, OperationalRecipient

_URL = "http://backend:8000/api/observability/status/"
_TOKEN = "monitor-secret"

_DOWN_PROBE = {
    "http_status": 503,
    "available": False,
    "database_status": "down",
    "cache_status": "up",
    "queue_status": "up",
    "failure_kind": "http_error",
}

_UP_PROBE = {
    "http_status": 200,
    "available": True,
    "database_status": "up",
    "cache_status": "up",
    "queue_status": "up",
    "failure_kind": "",
}


@pytest.fixture
def journal(tmp_path: object) -> Journal:
    return Journal(str(tmp_path) + "/journal.sqlite3")


def _status_request() -> HttpRequest:
    request = RequestFactory().get(
        "/api/observability/status/", HTTP_AUTHORIZATION=f"Bearer {_TOKEN}"
    )
    return request


@pytest.mark.django_db
def test_status_reports_503_when_database_is_down(settings: object) -> None:
    settings.OBSERVABILITY_MONITOR_TOKEN = _TOKEN  # type: ignore[attr-defined]
    with mock.patch.multiple(
        "apps.observability.api",
        check_database=mock.DEFAULT,
        check_cache=mock.DEFAULT,
        check_queue=mock.DEFAULT,
    ) as checks:
        checks["check_database"].return_value = False
        checks["check_cache"].return_value = True
        checks["check_queue"].return_value = True
        response = status_view(_status_request())

    assert isinstance(response, JsonResponse)
    assert response.status_code == 503
    payload = json.loads(response.content)
    assert payload["dependencies"]["database"] == "down"


@pytest.mark.django_db
def test_database_outage_alerts_and_recovers(journal: Journal, settings: object) -> None:
    settings.OBSERVABILITY_MONITOR_TOKEN = _TOKEN  # type: ignore[attr-defined]
    OperationalRecipient.objects.create(email="ops@example.com")

    with (
        mock.patch("apps.observability.monitor.probe_status", return_value=dict(_DOWN_PROBE)),
        mock.patch("time.sleep"),
    ):
        down = monitor.run_cycle(journal, _URL, _TOKEN)

    assert down["http_status"] == 503
    assert down["synced"] == 1
    assert HealthCheckResult.objects.filter(available=False).count() == 1
    incident = OperationalIncident.objects.get(incident_key="database")
    assert incident.state == OperationalIncident.State.OPEN
    assert len(mail.outbox) == 1
    assert "database" in mail.outbox[0].body

    with (
        mock.patch("apps.observability.monitor.probe_status", return_value=dict(_UP_PROBE)),
        mock.patch("time.sleep"),
    ):
        for _ in range(3):
            monitor.run_cycle(journal, _URL, _TOKEN)

    incident.refresh_from_db()
    assert incident.state == OperationalIncident.State.CLOSED
    assert len(mail.outbox) == 2
    assert "recovery" in mail.outbox[1].subject.lower()


@pytest.mark.django_db
def test_alert_budget_fits_two_minutes() -> None:
    smtp_worst = 3 * settings.EMAIL_TIMEOUT + sum(mailer._RETRY_DELAYS_SECONDS)
    budget = observability_monitor.CHECK_INTERVAL_SECONDS + monitor.HTTP_TIMEOUT_SECONDS
    assert budget + smtp_worst <= 120


def test_evaluations_from_probe_map_statuses() -> None:
    evaluations = monitor.evaluations_from_probe(
        {"database_status": "down", "cache_status": "up", "queue_status": "unknown"}
    )

    assert evaluations == {
        "database": engine.BREACH,
        "cache": engine.HEALTHY,
        "queue": engine.UNKNOWN,
    }
