import pytest
from django.db import IntegrityError

from apps.observability.models import OperationalEmailRequest


@pytest.mark.django_db
def test_email_request_dedup_key_is_unique() -> None:
    OperationalEmailRequest.objects.create(
        dedup_key="alert:db", kind=OperationalEmailRequest.Kind.ALERT
    )

    with pytest.raises(IntegrityError):
        OperationalEmailRequest.objects.create(
            dedup_key="alert:db", kind=OperationalEmailRequest.Kind.ALERT
        )


@pytest.mark.django_db
def test_email_request_starts_pending_with_zero_attempts() -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:abc", kind=OperationalEmailRequest.Kind.TEST
    )

    assert request.status == OperationalEmailRequest.Status.PENDING
    assert request.attempts == 0
    assert request.completed_at is None


@pytest.mark.django_db
def test_email_request_stores_safe_payload() -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:payload",
        kind=OperationalEmailRequest.Kind.TEST,
        payload={"metric": "database", "value": 42},
    )

    assert request.payload == {"metric": "database", "value": 42}
