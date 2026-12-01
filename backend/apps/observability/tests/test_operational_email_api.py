from datetime import date
from unittest import mock

import pytest
from django.core import mail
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


@pytest.mark.django_db
def test_superuser_can_send_test_email(superuser: User) -> None:
    OperationalRecipient.objects.create(email="ops@example.com")
    client = Client()
    client.force_login(superuser)

    with mock.patch("time.sleep"):
        response = client.post("/api/observability/emails/test/")

    assert response.status_code == 200
    assert response.json() == {"status": "sent"}
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ops@example.com"]


@pytest.mark.django_db
def test_regular_user_cannot_send_test_email(regular_user: User) -> None:
    client = Client()
    client.force_login(regular_user)

    response = client.post("/api/observability/emails/test/")

    assert response.status_code == 403


@pytest.mark.django_db
def test_test_email_fails_without_recipients(superuser: User) -> None:
    client = Client()
    client.force_login(superuser)

    response = client.post("/api/observability/emails/test/")

    assert response.status_code == 502
    assert response.json() == {"status": "failed", "code": "send_failed"}
