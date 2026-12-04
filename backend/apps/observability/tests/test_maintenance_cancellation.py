from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core import mail

from apps.observability import maintenance_service as service
from apps.observability.maintenance_service import MaintenanceRejected
from apps.observability.models import MaintenanceWindow, OperationalRecipient

UTC = ZoneInfo("UTC")
_NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


def _scheduled() -> MaintenanceWindow:
    return service.schedule_window(
        start_at=_NOW + timedelta(hours=25),
        end_at=_NOW + timedelta(hours=27),
        time_zone="Europe/Madrid",
        now=_NOW,
    )


@pytest.mark.django_db
def test_cancel_sends_one_email_and_removes_the_notice(recipient: OperationalRecipient) -> None:
    window = _scheduled()

    cancelled = service.cancel_window(window, now=_NOW)

    assert cancelled.status == MaintenanceWindow.Status.CANCELLED
    assert len(mail.outbox) == 2
    assert "cancelled" in mail.outbox[1].body
    assert service.scheduled_window() is None


@pytest.mark.django_db
def test_second_cancel_is_rejected_without_new_email(recipient: OperationalRecipient) -> None:
    window = _scheduled()
    service.cancel_window(window, now=_NOW)

    with pytest.raises(MaintenanceRejected) as error:
        service.cancel_window(window, now=_NOW)

    assert error.value.code == service.WINDOW_NOT_EDITABLE
    assert len(mail.outbox) == 2
