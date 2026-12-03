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


def _body(
    lead: timedelta = timedelta(hours=25), duration: timedelta = timedelta(hours=2)
) -> dict[str, str]:
    now = timezone.now().astimezone(UTC)
    return {
        "start_at": (now + lead).isoformat(),
        "end_at": (now + lead + duration).isoformat(),
        "time_zone": "Europe/Madrid",
    }


def _client(user: User | None) -> Client:
    client = Client()
    if user is not None:
        client.force_login(user)
    return client


@pytest.mark.django_db
def test_superuser_creates_the_future_window(superuser: User) -> None:
    response = _client(superuser).post(
        "/api/observability/maintenance/", _body(), content_type="application/json"
    )

    assert response.status_code == 201
    window = response.json()["window"]
    assert window["status"] == MaintenanceWindow.Status.SCHEDULED
    assert window["time_zone"] == "Europe/Madrid"


@pytest.mark.django_db
def test_regular_and_anonymous_users_are_denied(regular_user: User) -> None:
    assert (
        _client(regular_user)
        .post("/api/observability/maintenance/", _body(), content_type="application/json")
        .status_code
        == 403
    )
    assert (
        _client(None)
        .post("/api/observability/maintenance/", _body(), content_type="application/json")
        .status_code
        == 403
    )


@pytest.mark.django_db
def test_get_returns_none_without_window(superuser: User) -> None:
    response = _client(superuser).get("/api/observability/maintenance/")

    assert response.status_code == 200
    assert response.json() == {"window": None}


@pytest.mark.django_db
def test_create_with_invalid_body_is_rejected(superuser: User) -> None:
    response = _client(superuser).post(
        "/api/observability/maintenance/", {"start_at": "nope"}, content_type="application/json"
    )

    assert response.status_code == 400
    assert response.json() == {"code": "invalid_body"}


@pytest.mark.django_db
def test_create_with_insufficient_lead_is_rejected(superuser: User) -> None:
    response = _client(superuser).post(
        "/api/observability/maintenance/",
        _body(lead=timedelta(hours=23)),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json() == {"code": "insufficient_lead"}


@pytest.mark.django_db
def test_second_window_is_rejected(superuser: User) -> None:
    client = _client(superuser)
    client.post("/api/observability/maintenance/", _body(), content_type="application/json")

    response = client.post(
        "/api/observability/maintenance/",
        _body(lead=timedelta(hours=30)),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json() == {"code": "already_scheduled"}


@pytest.mark.django_db
def test_patch_modifies_the_window(superuser: User) -> None:
    client = _client(superuser)
    client.post("/api/observability/maintenance/", _body(), content_type="application/json")

    patched = _body(lead=timedelta(hours=48))
    response = client.patch(
        "/api/observability/maintenance/", patched, content_type="application/json"
    )

    assert response.status_code == 200
    assert response.json()["window"]["start_at"] == patched["start_at"]


@pytest.mark.django_db
def test_rejected_patch_keeps_previous_state(superuser: User) -> None:
    client = _client(superuser)
    created = client.post(
        "/api/observability/maintenance/", _body(), content_type="application/json"
    ).json()["window"]
    original_start = created["start_at"]

    response = client.patch(
        "/api/observability/maintenance/",
        _body(lead=timedelta(hours=1)),
        content_type="application/json",
    )

    assert response.status_code == 400
    assert response.json() == {"code": "insufficient_lead"}
    window = MaintenanceWindow.objects.get()
    assert window.start_at.isoformat() == original_start


@pytest.mark.django_db
def test_delete_cancels_the_window(superuser: User) -> None:
    client = _client(superuser)
    client.post("/api/observability/maintenance/", _body(), content_type="application/json")

    response = client.delete("/api/observability/maintenance/")

    assert response.status_code == 200
    assert response.json()["window"]["status"] == MaintenanceWindow.Status.CANCELLED
    assert client.get("/api/observability/maintenance/").json() == {"window": None}
    assert client.delete("/api/observability/maintenance/").status_code == 404
