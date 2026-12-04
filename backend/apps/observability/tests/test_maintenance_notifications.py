from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core import mail

from apps.observability import maintenance_service as service
from apps.observability.models import MaintenanceWindow, OperationalRecipient

UTC = ZoneInfo("UTC")
_NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


@pytest.mark.django_db
def test_schedule_announces_the_window(recipient: OperationalRecipient) -> None:
    window = service.schedule_window(
        start_at=_NOW + timedelta(hours=25),
        end_at=_NOW + timedelta(hours=27),
        time_zone="Europe/Madrid",
        now=_NOW,
    )

    assert window.status == MaintenanceWindow.Status.SCHEDULED
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ops@example.com"]
    assert "Europe/Madrid" in mail.outbox[0].body
    assert (_NOW + timedelta(hours=25)).isoformat() in mail.outbox[0].body


@pytest.mark.django_db
def test_modify_announces_the_updated_dates(recipient: OperationalRecipient) -> None:
    window = service.schedule_window(
        start_at=_NOW + timedelta(hours=25),
        end_at=_NOW + timedelta(hours=27),
        time_zone="Europe/Madrid",
        now=_NOW,
    )
    new_start = _NOW + timedelta(hours=48)

    service.modify_window(
        window,
        start_at=new_start,
        end_at=new_start + timedelta(hours=2),
        time_zone="Europe/Madrid",
        now=_NOW,
    )

    assert len(mail.outbox) == 2
    assert new_start.isoformat() in mail.outbox[1].body
    assert "Europe/Madrid" in mail.outbox[1].body


@pytest.mark.django_db
def test_identical_modify_sends_no_new_announcement(recipient: OperationalRecipient) -> None:
    window = service.schedule_window(
        start_at=_NOW + timedelta(hours=25),
        end_at=_NOW + timedelta(hours=27),
        time_zone="Europe/Madrid",
        now=_NOW,
    )

    service.modify_window(
        window,
        start_at=_NOW + timedelta(hours=26),
        end_at=_NOW + timedelta(hours=28),
        time_zone="Europe/Madrid",
        now=_NOW,
    )
    service.modify_window(
        window,
        start_at=_NOW + timedelta(hours=26),
        end_at=_NOW + timedelta(hours=28),
        time_zone="Europe/Madrid",
        now=_NOW,
    )

    assert len(mail.outbox) == 2
