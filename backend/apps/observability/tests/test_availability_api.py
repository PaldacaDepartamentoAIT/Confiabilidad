from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.observability.models import HealthCheckResult

UTC = ZoneInfo("UTC")
_FEB_1 = datetime(2026, 2, 1, tzinfo=UTC)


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
def test_superuser_reads_monthly_availability(superuser: User) -> None:
    HealthCheckResult.objects.create(
        slot=_FEB_1 - timedelta(minutes=200), available=True, http_status=200
    )
    client = Client()
    client.force_login(superuser)

    response = client.get("/api/observability/availability/?month=2026-01")

    assert response.status_code == 200
    assert response.json() == {
        "month": "2026-01",
        "no_data": False,
        "availability": 0.5,
        "target": 99.5,
        "met": False,
        "expected": 200,
        "correct": 1,
    }


@pytest.mark.django_db
def test_availability_reports_no_data_without_checks(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    response = client.get("/api/observability/availability/")

    assert response.status_code == 200
    body = response.json()
    assert body["no_data"] is True
    assert body["availability"] is None
    assert body["met"] is None
    assert body["target"] == 99.5


@pytest.mark.django_db
def test_availability_rejects_invalid_month(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    response = client.get("/api/observability/availability/?month=2026-13")

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_month"}


@pytest.mark.django_db
def test_regular_user_cannot_read_availability(regular_user: User) -> None:
    client = Client()
    client.force_login(regular_user)

    response = client.get("/api/observability/availability/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_anonymous_cannot_read_availability() -> None:
    client = Client()

    response = client.get("/api/observability/availability/")

    assert response.status_code == 403
