from datetime import date, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.observability.models import MaintenanceWindow

UTC = ZoneInfo("UTC")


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


def _client(user: User | None) -> Client:
    client = Client()
    if user is not None:
        client.force_login(user)
    return client


@pytest.mark.django_db
def test_access_distinguishes_superusers(superuser: User, regular_user: User) -> None:
    assert _client(superuser).get("/api/observability/access/").json() == {"is_superuser": True}
    assert _client(regular_user).get("/api/observability/access/").json() == {"is_superuser": False}


@pytest.mark.django_db
def test_access_requires_authentication() -> None:
    response = _client(None).get("/api/observability/access/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_next_window_is_visible_to_authenticated_users(regular_user: User) -> None:
    now = timezone.now().astimezone(UTC)
    MaintenanceWindow.objects.create(
        start_at=now + timedelta(hours=25),
        end_at=now + timedelta(hours=27),
        time_zone="Europe/Madrid",
        status=MaintenanceWindow.Status.SCHEDULED,
    )

    response = _client(regular_user).get("/api/observability/maintenance/next/")

    assert response.status_code == 200
    window = response.json()["window"]
    assert window["time_zone"] == "Europe/Madrid"
    assert window["status"] == MaintenanceWindow.Status.SCHEDULED


@pytest.mark.django_db
def test_next_window_requires_authentication() -> None:
    response = _client(None).get("/api/observability/maintenance/next/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_next_window_is_none_without_a_scheduled_one(regular_user: User) -> None:
    response = _client(regular_user).get("/api/observability/maintenance/next/")

    assert response.status_code == 200
    assert response.json() == {"window": None}
