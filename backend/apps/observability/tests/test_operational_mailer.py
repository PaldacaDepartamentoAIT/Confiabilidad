from unittest import mock

import pytest
from django.core import mail
from django.utils import timezone

from apps.observability.mailer import send_operational_email
from apps.observability.models import OperationalEmailRequest, OperationalRecipient


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


@pytest.mark.django_db
def test_send_operational_email_success(recipient: OperationalRecipient) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key=f"test:{timezone.now().isoformat()}",
        kind=OperationalEmailRequest.Kind.TEST,
        payload={"check": "smtp"},
    )

    with mock.patch("time.sleep"):
        result = send_operational_email(request)

    assert result is True
    request.refresh_from_db()
    assert request.status == OperationalEmailRequest.Status.SENT
    assert request.attempts == 1
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ops@example.com"]
    assert "operational channel is working" in mail.outbox[0].body


@pytest.mark.django_db
def test_send_operational_email_fails_without_recipients() -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:no-recipients", kind=OperationalEmailRequest.Kind.TEST
    )

    result = send_operational_email(request)

    assert result is False
    request.refresh_from_db()
    assert request.status == OperationalEmailRequest.Status.FAILED
    assert request.attempts == 1


@pytest.mark.django_db
def test_send_operational_email_retries_three_times(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:retry", kind=OperationalEmailRequest.Kind.TEST
    )

    with (
        mock.patch("time.sleep"),
        mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")),
    ):
        result = send_operational_email(request)

    assert result is False
    request.refresh_from_db()
    assert request.status == OperationalEmailRequest.Status.FAILED
    assert request.attempts == 3


@pytest.mark.django_db
def test_send_operational_email_recovers_on_second_attempt(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:second-attempt", kind=OperationalEmailRequest.Kind.TEST
    )

    with (
        mock.patch("time.sleep"),
        mock.patch(
            "django.core.mail.EmailMessage.send",
            side_effect=[OSError("temporary"), None],
        ),
    ):
        result = send_operational_email(request)

    assert result is True
    request.refresh_from_db()
    assert request.status == OperationalEmailRequest.Status.SENT
    assert request.attempts == 2
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_send_operational_email_uses_retry_delays(
    recipient: OperationalRecipient,
) -> None:
    request = OperationalEmailRequest.objects.create(
        dedup_key="test:delays", kind=OperationalEmailRequest.Kind.TEST
    )

    with (
        mock.patch("time.sleep") as sleep_mock,
        mock.patch("django.core.mail.EmailMessage.send", side_effect=OSError("smtp down")),
    ):
        send_operational_email(request)

    expected_calls = [mock.call(5), mock.call(15)]
    assert sleep_mock.call_args_list == expected_calls
