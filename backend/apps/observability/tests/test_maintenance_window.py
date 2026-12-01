from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.db import IntegrityError

from apps.observability.models import MaintenanceWindow

UTC = ZoneInfo("UTC")
START = datetime(2026, 3, 10, tzinfo=UTC)
END = START + timedelta(hours=1)


def _create(start: datetime, end: datetime, **overrides: Any) -> MaintenanceWindow:
    fields: dict[str, Any] = {"start_at": start, "end_at": end, "time_zone": "Europe/Madrid"}
    fields.update(overrides)
    return MaintenanceWindow.objects.create(**fields)


@pytest.mark.django_db
def test_maintenance_window_orders_by_start() -> None:
    day = timedelta(days=1)
    late = _create(START + day * 2, END + day * 2)
    early = _create(START, END, status=MaintenanceWindow.Status.COMPLETED)
    middle = _create(START + day, END + day, status=MaintenanceWindow.Status.ACTIVE)

    windows = list(MaintenanceWindow.objects.all())

    assert windows == [early, middle, late]


@pytest.mark.django_db
def test_maintenance_window_defaults_to_scheduled() -> None:
    window = _create(START, END)

    assert window.status == MaintenanceWindow.Status.SCHEDULED
    assert window.announced_at is None
    assert window.cancelled_at is None


@pytest.mark.django_db
def test_maintenance_window_allows_single_scheduled_only() -> None:
    _create(START, END)

    with pytest.raises(IntegrityError):
        _create(START + timedelta(days=1), END + timedelta(days=1))


@pytest.mark.django_db
def test_maintenance_window_allows_new_scheduled_after_cancel() -> None:
    first = _create(START, END)
    first.status = MaintenanceWindow.Status.CANCELLED
    first.save()

    second = _create(START + timedelta(days=1), END + timedelta(days=1))

    assert second.status == MaintenanceWindow.Status.SCHEDULED


def test_maintenance_window_covers_half_open_interval() -> None:
    window = MaintenanceWindow(start_at=START, end_at=END, time_zone="Europe/Madrid")

    assert window.covers(START)
    assert window.covers(END - timedelta(seconds=1))
    assert not window.covers(END)
    assert not window.covers(START - timedelta(seconds=1))


@pytest.mark.django_db
def test_maintenance_window_rejects_end_equal_to_start() -> None:
    with pytest.raises(IntegrityError):
        _create(START, START)


@pytest.mark.django_db
def test_maintenance_window_rejects_end_before_start() -> None:
    with pytest.raises(IntegrityError):
        _create(START, START - timedelta(hours=1))
