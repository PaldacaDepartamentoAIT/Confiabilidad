from datetime import date
from unittest import mock

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.observability.models import EmailFailureEvent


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


@pytest.fixture
def regular_user() -> User:
    return User.objects.create_user(
        email="regular@example.com",
        password="secure-password-123",
        name="Regular User",
        birthdate=date(1990, 1, 1),
        country="ES",
    )


@pytest.mark.django_db
def test_superuser_reads_current_metrics(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    with (
        mock.patch("apps.observability.metrics.error_rate", return_value=(120, 6, 0.05)),
        mock.patch("apps.observability.metrics.auth_p95", return_value=(40, 1.2)),
        mock.patch("apps.observability.inventory.unfinished_count", return_value=0),
    ):
        response = client.get("/api/observability/metrics/")

    assert response.status_code == 200
    assert response.json() == {
        "window_minutes": 5,
        "totals": 120,
        "errors": 6,
        "rate": 0.05,
        "samples": 40,
        "p95": 1.2,
        "email_failures": {"total": 0, "by_origin": {}},
        "unfinished_tasks": 0,
    }


@pytest.mark.django_db
def test_metrics_expose_the_email_failure_breakdown(superuser: User) -> None:
    EmailFailureEvent.objects.create(origin=EmailFailureEvent.Origin.PURGE, error_type="OSError")
    EmailFailureEvent.objects.create(
        origin=EmailFailureEvent.Origin.ALERT, error_type="TimeoutError"
    )
    client = Client()
    client.force_login(superuser)

    with (
        mock.patch("apps.observability.metrics.error_rate", return_value=None),
        mock.patch("apps.observability.metrics.auth_p95", return_value=None),
        mock.patch("apps.observability.inventory.unfinished_count", return_value=0),
    ):
        response = client.get("/api/observability/metrics/")

    assert response.status_code == 200
    body = response.json()
    assert body["email_failures"] == {"total": 2, "by_origin": {"purge": 1, "alert": 1}}


@pytest.mark.django_db
def test_metrics_report_nulls_without_data(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    with (
        mock.patch("apps.observability.metrics.error_rate", return_value=None),
        mock.patch("apps.observability.metrics.auth_p95", return_value=None),
        mock.patch("apps.observability.inventory.unfinished_count", return_value=0),
    ):
        response = client.get("/api/observability/metrics/")

    assert response.status_code == 200
    assert response.json() == {
        "window_minutes": 5,
        "totals": 0,
        "errors": 0,
        "rate": None,
        "samples": 0,
        "p95": None,
        "email_failures": {"total": 0, "by_origin": {}},
        "unfinished_tasks": 0,
    }


@pytest.mark.django_db
def test_metrics_unavailable_when_redis_fails(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    with mock.patch("apps.observability.metrics.error_rate", side_effect=OSError("down")):
        response = client.get("/api/observability/metrics/")

    assert response.status_code == 503
    assert response.json() == {"code": "metrics_unavailable"}


@pytest.mark.django_db
def test_regular_user_cannot_read_metrics(regular_user: User) -> None:
    client = Client()
    client.force_login(regular_user)

    response = client.get("/api/observability/metrics/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_anonymous_cannot_read_metrics() -> None:
    client = Client()

    response = client.get("/api/observability/metrics/")

    assert response.status_code == 403
