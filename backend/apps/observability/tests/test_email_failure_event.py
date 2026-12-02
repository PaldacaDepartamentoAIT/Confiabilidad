from uuid import UUID

import pytest

from apps.observability.models import EmailFailureEvent


@pytest.mark.django_db
def test_email_failure_event_stores_only_safe_fields() -> None:
    event = EmailFailureEvent.objects.create(
        origin=EmailFailureEvent.Origin.PURGE, error_type="SMTPConnectError"
    )

    assert isinstance(event.pk, UUID)
    assert event.failed_at is not None
    assert event.origin == EmailFailureEvent.Origin.PURGE
    assert event.error_type == "SMTPConnectError"


@pytest.mark.django_db
def test_email_failure_event_has_no_recipient_or_content_fields() -> None:
    field_names = {field.name for field in EmailFailureEvent._meta.get_fields()}

    assert field_names == {"id", "failed_at", "origin", "error_type"}
