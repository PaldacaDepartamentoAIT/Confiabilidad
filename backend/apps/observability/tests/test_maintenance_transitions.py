from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.core import mail
from django.utils import timezone

from apps.observability import availability, engine, notifications
from apps.observability import maintenance_service as service
from apps.observability.models import HealthCheckResult, MaintenanceWindow, OperationalRecipient

UTC = ZoneInfo("UTC")
_FEB_1 = datetime(2026, 2, 1, tzinfo=UTC)
_NOW = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)


@pytest.fixture
def recipient() -> OperationalRecipient:
    return OperationalRecipient.objects.create(email="ops@example.com")


@pytest.mark.django_db
def test_window_becomes_active_inside_its_interval() -> None:
    MaintenanceWindow.objects.create(
        start_at=_NOW - timedelta(minutes=10),
        end_at=_NOW + timedelta(minutes=50),
        time_zone="UTC",
        status=MaintenanceWindow.Status.SCHEDULED,
    )

    service.transition_windows(now=_NOW)

    window = MaintenanceWindow.objects.get()
    assert window.status == MaintenanceWindow.Status.ACTIVE


@pytest.mark.django_db
def test_windows_past_their_end_become_completed() -> None:
    MaintenanceWindow.objects.create(
        start_at=_NOW - timedelta(hours=2),
        end_at=_NOW - timedelta(hours=1),
        time_zone="UTC",
        status=MaintenanceWindow.Status.SCHEDULED,
    )
    MaintenanceWindow.objects.create(
        start_at=_NOW - timedelta(hours=3),
        end_at=_NOW - timedelta(hours=2),
        time_zone="UTC",
        status=MaintenanceWindow.Status.ACTIVE,
    )

    service.transition_windows(now=_NOW)

    assert MaintenanceWindow.objects.filter(status=MaintenanceWindow.Status.COMPLETED).count() == 2


@pytest.mark.django_db
def test_active_window_still_excludes_availability_minutes() -> None:
    start = _FEB_1 - timedelta(minutes=200)
    MaintenanceWindow.objects.create(
        start_at=start,
        end_at=start + timedelta(minutes=60),
        time_zone="UTC",
        status=MaintenanceWindow.Status.ACTIVE,
    )
    HealthCheckResult.objects.bulk_create(
        HealthCheckResult(slot=slot, available=True, http_status=200)
        for slot in (start + timedelta(minutes=60 + offset) for offset in range(140))
    )

    report = availability.monthly_availability(2026, 1)

    assert report is not None
    assert report.expected == 140
    assert report.correct == 140
    assert report.availability == 100.0


@pytest.mark.django_db
def test_maintenance_does_not_silence_alerts_or_recoveries(
    recipient: OperationalRecipient,
) -> None:
    MaintenanceWindow.objects.create(
        start_at=timezone.now() - timedelta(minutes=10),
        end_at=timezone.now() + timedelta(minutes=50),
        time_zone="UTC",
        status=MaintenanceWindow.Status.ACTIVE,
    )

    outcome = notifications.notify_evaluation("database", engine.BREACH)

    assert outcome == engine.OPENED
    assert len(mail.outbox) == 1

    notifications.notify_evaluation("database", engine.HEALTHY)
    notifications.notify_evaluation("database", engine.HEALTHY)
    recovery = notifications.notify_evaluation("database", engine.HEALTHY)

    assert recovery == engine.CLOSED
    assert len(mail.outbox) == 2
