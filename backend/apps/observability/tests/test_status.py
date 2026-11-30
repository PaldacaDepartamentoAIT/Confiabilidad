from datetime import date
from unittest import mock

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest
from django.test import Client, RequestFactory

from apps.accounts.models import User
from apps.observability.api import status_view


@pytest.fixture
def admin_user() -> User:
    return User.objects.create_user(
        email="admin@example.com",
        password="secure-password-123",
        name="Admin User",
        birthdate=date(1990, 1, 1),
        country="ES",
        is_staff=True,
    )


def _request_for(user: object) -> HttpRequest:
    request = RequestFactory().get("/api/observability/status/")
    request.user = user  # type: ignore[assignment]
    return request


@pytest.mark.django_db
def test_status_endpoint_returns_200_for_active_staff_admin(admin_user: User) -> None:
    client = Client()
    client.force_login(admin_user)

    response = client.get("/api/observability/status/")

    assert response.status_code == 200
    assert response.json() == {
        "status": "available",
        "dependencies": {
            "database": "up",
            "cache": "up",
            "queue": "up",
        },
    }


@pytest.mark.django_db
def test_status_endpoint_allows_superuser_without_staff_flag() -> None:
    superuser = User.objects.create_user(
        email="root@example.com",
        password="secure-password-123",
        name="Root User",
        birthdate=date(1990, 1, 1),
        country="ES",
        is_superuser=True,
    )

    with mock.patch.multiple(
        "apps.observability.api",
        check_database=mock.DEFAULT,
        check_cache=mock.DEFAULT,
        check_queue=mock.DEFAULT,
    ) as checks:
        checks["check_database"].return_value = True
        checks["check_cache"].return_value = True
        checks["check_queue"].return_value = True

        response = status_view(_request_for(superuser))

    assert response.status_code == 200
    assert response.json()["status"] == "available"


@pytest.mark.django_db
def test_status_endpoint_returns_503_when_one_dependency_is_down(admin_user: User) -> None:
    with mock.patch.multiple(
        "apps.observability.api",
        check_database=mock.DEFAULT,
        check_cache=mock.DEFAULT,
        check_queue=mock.DEFAULT,
    ) as checks:
        checks["check_database"].return_value = False
        checks["check_cache"].return_value = True
        checks["check_queue"].return_value = True

        response = status_view(_request_for(admin_user))

    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "dependencies": {
            "database": "down",
            "cache": "up",
            "queue": "up",
        },
    }


@pytest.mark.django_db
def test_status_endpoint_reports_every_dependency_even_when_all_fail(
    admin_user: User,
) -> None:
    with mock.patch.multiple(
        "apps.observability.api",
        check_database=mock.DEFAULT,
        check_cache=mock.DEFAULT,
        check_queue=mock.DEFAULT,
    ) as checks:
        checks["check_database"].return_value = False
        checks["check_cache"].return_value = False
        checks["check_queue"].return_value = False

        response = status_view(_request_for(admin_user))

    assert response.status_code == 503
    assert response.json()["dependencies"] == {
        "database": "down",
        "cache": "down",
        "queue": "down",
    }


@pytest.mark.django_db
def test_status_endpoint_rejects_anonymous_and_non_admin_users() -> None:
    anonymous_response = status_view(_request_for(AnonymousUser()))
    assert anonymous_response.status_code == 401
    assert anonymous_response.json() == {"code": "unauthenticated"}

    regular_user = User.objects.create_user(
        email="regular@example.com",
        password="secure-password-123",
        name="Regular User",
        birthdate=date(1990, 1, 1),
        country="ES",
    )
    regular_response = status_view(_request_for(regular_user))
    assert regular_response.status_code == 403
    assert regular_response.json() == {"code": "forbidden"}


@pytest.mark.django_db
def test_status_endpoint_rejects_inactive_admin(admin_user: User) -> None:
    admin_user.is_active = False
    admin_user.save(update_fields=["is_active"])

    response = status_view(_request_for(admin_user))

    assert response.status_code == 403
    assert response.json() == {"code": "forbidden"}


@pytest.mark.django_db
def test_status_response_contains_no_sensitive_error_details(admin_user: User) -> None:
    with mock.patch.multiple(
        "apps.observability.api",
        check_database=mock.DEFAULT,
        check_cache=mock.DEFAULT,
        check_queue=mock.DEFAULT,
    ) as checks:
        checks["check_database"].return_value = False
        checks["check_cache"].return_value = False
        checks["check_queue"].return_value = False

        response = status_view(_request_for(admin_user))

    payload = response.json()
    assert set(payload) == {"status", "dependencies"}
    assert set(payload["dependencies"]) == {"database", "cache", "queue"}
