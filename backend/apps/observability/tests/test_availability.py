import json
from datetime import datetime, timedelta
from io import StringIO
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from django.core.management import call_command

from apps.observability.models import HealthCheckResult, MaintenanceWindow

UTC = ZoneInfo("UTC")
_FEB_1 = datetime(2026, 2, 1, tzinfo=UTC)


def _tail(count: int) -> datetime:
    """Inicio de una franja de `count` minutos que termina en 2026-02-01T00:00Z."""
    return _FEB_1 - timedelta(minutes=count)


def _minutes(start: datetime, count: int) -> list[datetime]:
    return [start + timedelta(minutes=i) for i in range(count)]


def _record(slots: list[datetime], available: bool = True) -> None:
    HealthCheckResult.objects.bulk_create(
        HealthCheckResult(slot=slot, available=available, http_status=200 if available else 503)
        for slot in slots
    )


def _report(month: str) -> dict[str, Any]:
    out = StringIO()
    call_command("observability_availability", month=month, stdout=out)
    report: dict[str, Any] = json.loads(out.getvalue())
    return report


@pytest.mark.django_db
def test_availability_reports_target_with_one_failed_minute() -> None:
    _record(_minutes(_tail(200), 199))
    _record([_FEB_1 - timedelta(minutes=1)], available=False)

    report = _report("2026-01")

    assert report == {
        "month": "2026-01",
        "no_data": False,
        "availability": 99.5,
        "target": 99.5,
        "met": True,
        "expected": 200,
        "correct": 199,
    }


@pytest.mark.django_db
def test_availability_counts_missing_minutes_as_failures() -> None:
    _record(_minutes(_tail(200), 197))

    report = _report("2026-01")

    assert report["expected"] == 200
    assert report["correct"] == 197
    assert report["availability"] == 98.5
    assert report["met"] is False


@pytest.mark.django_db
def test_availability_excludes_scheduled_maintenance() -> None:
    start = _tail(200)
    MaintenanceWindow.objects.create(
        start_at=start, end_at=start + timedelta(minutes=60), time_zone="UTC"
    )
    _record([start], available=False)
    _record([start + timedelta(minutes=20)], available=False)
    _record(_minutes(start + timedelta(minutes=60), 140))

    report = _report("2026-01")

    assert report == {
        "month": "2026-01",
        "no_data": False,
        "availability": 100.0,
        "target": 99.5,
        "met": True,
        "expected": 140,
        "correct": 140,
    }


@pytest.mark.django_db
def test_availability_ignores_cancelled_maintenance() -> None:
    start = _tail(200)
    MaintenanceWindow.objects.create(
        start_at=start,
        end_at=start + timedelta(minutes=60),
        time_zone="UTC",
        status=MaintenanceWindow.Status.CANCELLED,
    )
    _record([start], available=False)
    _record([start + timedelta(minutes=20)], available=False)
    _record(_minutes(start + timedelta(minutes=60), 140))

    report = _report("2026-01")

    assert report["expected"] == 200
    assert report["correct"] == 140
    assert report["availability"] == 70.0
    assert report["met"] is False


@pytest.mark.django_db
def test_availability_is_no_data_when_all_checks_inside_maintenance() -> None:
    start = _tail(200)
    MaintenanceWindow.objects.create(start_at=start, end_at=_FEB_1, time_zone="UTC")
    _record(_minutes(start, 200))

    report = _report("2026-01")

    assert report["no_data"] is True
    assert report["availability"] is None
    assert report["met"] is None
    assert report["expected"] == 0


@pytest.mark.django_db
def test_availability_is_no_data_without_any_checks() -> None:
    report = _report("2026-01")

    assert report["no_data"] is True
    assert report["availability"] is None
    assert report["expected"] == 0


@pytest.mark.django_db
def test_availability_counts_from_activation_not_month_start() -> None:
    activation = datetime(2026, 1, 15, 12, tzinfo=UTC)
    _record(_minutes(activation, 60))

    report = _report("2026-01")

    assert report["expected"] == 23760
    assert report["correct"] == 60
    assert report["availability"] == 0.25
    assert report["met"] is False
