from datetime import date

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.observability.models import OperationalRecipient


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


@pytest.fixture
def staff_user() -> User:
    return User.objects.create_user(
        email="staff@example.com",
        password="secure-password-123",
        name="Staff User",
        birthdate=date(1990, 1, 1),
        country="ES",
        is_staff=True,
    )


def _client_for(user: User) -> Client:
    client = Client()
    client.force_login(user)
    return client


@pytest.mark.django_db
def test_superuser_can_list_recipients(superuser: User) -> None:
    recipient = OperationalRecipient.objects.create(email="ops@example.com")
    client = _client_for(superuser)

    response = client.get("/api/observability/recipients/")

    assert response.status_code == 200
    assert response.json() == {"recipients": [{"id": recipient.pk, "email": "ops@example.com"}]}


@pytest.mark.django_db
def test_superuser_can_add_recipient(superuser: User) -> None:
    client = _client_for(superuser)

    response = client.post(
        "/api/observability/recipients/",
        data={"email": "new@example.com"},
        content_type="application/json",
    )

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert OperationalRecipient.objects.filter(email="new@example.com").exists()


@pytest.mark.django_db
def test_adding_duplicate_recipient_returns_conflict(superuser: User) -> None:
    OperationalRecipient.objects.create(email="dup@example.com")
    client = _client_for(superuser)

    response = client.post(
        "/api/observability/recipients/",
        data={"email": "dup@example.com"},
        content_type="application/json",
    )

    assert response.status_code == 409


@pytest.mark.django_db
def test_adding_invalid_email_returns_bad_request(superuser: User) -> None:
    client = _client_for(superuser)

    response = client.post(
        "/api/observability/recipients/",
        data={"email": "not-an-email"},
        content_type="application/json",
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_superuser_can_delete_recipient(superuser: User) -> None:
    recipient = OperationalRecipient.objects.create(email="gone@example.com")
    client = _client_for(superuser)

    response = client.delete(f"/api/observability/recipients/{recipient.pk}/")

    assert response.status_code == 204
    assert not OperationalRecipient.objects.filter(pk=recipient.pk).exists()


@pytest.mark.django_db
def test_deleting_missing_recipient_returns_not_found(superuser: User) -> None:
    client = _client_for(superuser)

    response = client.delete("/api/observability/recipients/999/")

    assert response.status_code == 404


@pytest.mark.django_db
def test_regular_user_cannot_manage_recipients(regular_user: User) -> None:
    client = _client_for(regular_user)

    get_response = client.get("/api/observability/recipients/")
    post_response = client.post(
        "/api/observability/recipients/",
        data={"email": "x@example.com"},
        content_type="application/json",
    )

    assert get_response.status_code == 403
    assert post_response.status_code == 403


@pytest.mark.django_db
def test_staff_user_cannot_manage_recipients(staff_user: User) -> None:
    client = _client_for(staff_user)

    response = client.get("/api/observability/recipients/")

    assert response.status_code == 403
