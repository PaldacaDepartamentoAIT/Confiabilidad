from datetime import date
from unittest import mock

import pytest
from django.test import Client
from django_celery_beat.models import IntervalSchedule, PeriodicTask

from apps.accounts.models import User
from apps.emails.models import OutboundEmail
from apps.observability import inventory


@pytest.fixture
def superuser() -> User:
    return User.objects.create_user(
        email="root@example.com",
        password="secure-password-123",
        name="Root User",
        birthdate=date(1990, 1, 1),
        country="ES",
        is_superuser=True,
    )


@pytest.mark.django_db
def test_unfinished_count_includes_all_four_states() -> None:
    client = mock.Mock()
    client.hlen.return_value = 4
    with mock.patch("apps.observability.inventory._redis_client", return_value=client):
        count = inventory.unfinished_count()

    assert count == 4


@pytest.mark.django_db
def test_outbox_rows_and_periodic_definitions_do_not_count() -> None:
    OutboundEmail.objects.create(
        kind="password_changed", locale="es", recipient="ana@example.com", context={"name": "Ana"}
    )
    interval = IntervalSchedule.objects.create(every=60, period=IntervalSchedule.SECONDS)
    PeriodicTask.objects.create(
        name="beat-demo", task="apps.core.tasks.record_ping", interval=interval
    )
    client = mock.Mock()
    client.hlen.return_value = 4

    with mock.patch("apps.observability.inventory._redis_client", return_value=client):
        count = inventory.unfinished_count()

    assert count == 4


@pytest.mark.django_db
def test_metrics_api_exposes_unfinished_tasks(superuser: User) -> None:
    client_http = Client()
    client_http.force_login(superuser)

    with (
        mock.patch("apps.observability.metrics.error_rate", return_value=None),
        mock.patch("apps.observability.metrics.auth_p95", return_value=None),
        mock.patch("apps.observability.inventory.unfinished_count", return_value=7),
    ):
        response = client_http.get("/api/observability/metrics/")

    assert response.status_code == 200
    assert response.json()["unfinished_tasks"] == 7
