from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from apps.observability import maintenance_service as service
from apps.observability.maintenance_service import MaintenanceRejected
from apps.observability.models import MaintenanceWindow

UTC = ZoneInfo("UTC")
_NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)


def _fields(lead: timedelta, duration: timedelta = timedelta(hours=2)) -> dict[str, Any]:
    return {
        "start_at": _NOW + lead,
        "end_at": _NOW + lead + duration,
        "time_zone": "Europe/Madrid",
        "now": _NOW,
    }


def _window(status: str, lead: timedelta = timedelta(hours=25)) -> MaintenanceWindow:
    return MaintenanceWindow.objects.create(
        start_at=_NOW + lead,
        end_at=_NOW + lead + timedelta(hours=2),
        time_zone="Europe/Madrid",
        status=status,
    )


@pytest.mark.django_db
def test_schedule_accepts_exactly_twenty_four_hours() -> None:
    window = service.schedule_window(**_fields(timedelta(hours=24)))

    assert window.status == MaintenanceWindow.Status.SCHEDULED
    assert window.announced_at == _NOW


@pytest.mark.django_db
def test_schedule_rejects_insufficient_lead() -> None:
    with pytest.raises(MaintenanceRejected) as error:
        service.schedule_window(**_fields(timedelta(hours=24) - timedelta(minutes=1)))

    assert error.value.code == service.INSUFFICIENT_LEAD


@pytest.mark.django_db
def test_schedule_rejects_end_not_after_start() -> None:
    equal = _fields(timedelta(hours=25))
    equal["end_at"] = equal["start_at"]
    with pytest.raises(MaintenanceRejected) as error:
        service.schedule_window(**equal)

    assert error.value.code == service.END_NOT_AFTER_START


@pytest.mark.django_db
def test_schedule_rejects_invalid_time_zone() -> None:
    fields = _fields(timedelta(hours=25))
    fields["time_zone"] = "No/Such_Zone"
    with pytest.raises(MaintenanceRejected) as error:
        service.schedule_window(**fields)

    assert error.value.code == service.INVALID_TIME_ZONE


@pytest.mark.django_db
def test_schedule_rejects_a_second_scheduled_window() -> None:
    service.schedule_window(**_fields(timedelta(hours=25)))

    with pytest.raises(MaintenanceRejected) as error:
        service.schedule_window(**_fields(timedelta(hours=30)))

    assert error.value.code == service.ALREADY_SCHEDULED


@pytest.mark.django_db
def test_modify_updates_the_window() -> None:
    window = _window(MaintenanceWindow.Status.SCHEDULED)

    updated = service.modify_window(
        window,
        start_at=_NOW + timedelta(hours=48),
        end_at=_NOW + timedelta(hours=50),
        time_zone="Europe/Madrid",
        now=_NOW,
    )

    assert updated.start_at == _NOW + timedelta(hours=48)
    assert updated.announced_at == _NOW


@pytest.mark.django_db
def test_rejected_modify_keeps_previous_state() -> None:
    window = _window(MaintenanceWindow.Status.SCHEDULED)

    with pytest.raises(MaintenanceRejected) as error:
        service.modify_window(
            window,
            start_at=_NOW + timedelta(hours=2),
            end_at=_NOW + timedelta(hours=3),
            time_zone="Europe/Madrid",
            now=_NOW,
        )

    assert error.value.code == service.INSUFFICIENT_LEAD
    window.refresh_from_db()
    assert window.start_at == _NOW + timedelta(hours=25)


@pytest.mark.django_db
def test_active_window_is_immutable() -> None:
    window = _window(MaintenanceWindow.Status.ACTIVE)

    with pytest.raises(MaintenanceRejected) as modify_error:
        service.modify_window(
            window,
            start_at=_NOW + timedelta(hours=48),
            end_at=_NOW + timedelta(hours=50),
            time_zone="Europe/Madrid",
            now=_NOW,
        )
    with pytest.raises(MaintenanceRejected) as cancel_error:
        service.cancel_window(window, now=_NOW)

    assert modify_error.value.code == service.WINDOW_NOT_EDITABLE
    assert cancel_error.value.code == service.WINDOW_NOT_EDITABLE


@pytest.mark.django_db
def test_started_window_is_not_editable() -> None:
    window = _window(MaintenanceWindow.Status.SCHEDULED, lead=-timedelta(minutes=1))

    with pytest.raises(MaintenanceRejected) as error:
        service.cancel_window(window, now=_NOW)

    assert error.value.code == service.WINDOW_NOT_EDITABLE


@pytest.mark.django_db
def test_cancel_sets_the_cancelled_state() -> None:
    window = _window(MaintenanceWindow.Status.SCHEDULED)

    cancelled = service.cancel_window(window, now=_NOW)

    assert cancelled.status == MaintenanceWindow.Status.CANCELLED
    assert cancelled.cancelled_at == _NOW
