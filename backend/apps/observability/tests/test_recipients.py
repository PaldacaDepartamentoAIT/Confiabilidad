import pytest
from django.db import IntegrityError

from apps.observability.models import OperationalRecipient


@pytest.mark.django_db
def test_recipient_email_is_normalized_to_lowercase() -> None:
    recipient = OperationalRecipient.objects.create(email="OPS@Example.COM")

    recipient.refresh_from_db()

    assert recipient.email == "ops@example.com"


@pytest.mark.django_db
def test_recipient_email_is_unique() -> None:
    OperationalRecipient.objects.create(email="ops@example.com")

    with pytest.raises(IntegrityError):
        OperationalRecipient.objects.create(email="ops@example.com")


@pytest.mark.django_db
def test_recipient_strips_whitespace() -> None:
    recipient = OperationalRecipient.objects.create(email="  ops@example.com  ")

    assert recipient.email == "ops@example.com"
