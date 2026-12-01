import calendar
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.observability.models import HealthCheckResult, MaintenanceWindow

TARGET_PERCENT = 99.5

_UTC = ZoneInfo("UTC")
_MINUTE = timedelta(minutes=1)


@dataclass(frozen=True)
class MonthlyAvailability:
    year: int
    month: int
    no_data: bool
    expected: int
    correct: int
    availability: float | None
    met: bool | None


def resolve_month(raw: str | None, *, now: datetime | None = None) -> tuple[int, int] | None:
    """Convierte `YYYY-MM` en `(año, mes)`; sin valor usa el mes UTC actual."""
    if not raw:
        moment = now.astimezone(_UTC) if now is not None else timezone.now()
        return moment.year, moment.month
    try:
        parsed = datetime.strptime(raw, "%Y-%m")
    except ValueError:
        return None
    return parsed.year, parsed.month


def payload(result: MonthlyAvailability) -> dict[str, Any]:
    return {
        "month": f"{result.year:04d}-{result.month:02d}",
        "no_data": result.no_data,
        "availability": result.availability,
        "target": TARGET_PERCENT,
        "met": result.met,
        "expected": result.expected,
        "correct": result.correct,
    }


def _month_bounds(year: int, month: int) -> tuple[datetime, datetime]:
    start = datetime(year, month, 1, tzinfo=_UTC)
    days = calendar.monthrange(year, month)[1]
    return start, start + timedelta(days=days)


def _expected_minutes(
    activation: datetime,
    start: datetime,
    end: datetime,
    windows: list[MaintenanceWindow],
) -> int:
    """Ranuras esperadas desde la activación, excluyendo ventanas no canceladas."""
    effective_start = max(start, activation)
    expected = (end - effective_start) // _MINUTE
    for window in windows:
        window_start = max(window.start_at, effective_start)
        window_end = min(window.end_at, end)
        if window_end > window_start:
            expected -= (window_end - window_start) // _MINUTE
    return int(expected)


def monthly_availability(year: int, month: int) -> MonthlyAvailability:
    start, end = _month_bounds(year, month)
    activation = (
        HealthCheckResult.objects.order_by("slot").values_list("slot", flat=True).first()
    )
    windows = list(
        MaintenanceWindow.objects.exclude(status=MaintenanceWindow.Status.CANCELLED).filter(
            end_at__gt=start, start_at__lt=end
        )
    )
    checks = list(HealthCheckResult.objects.filter(slot__gte=start, slot__lt=end))
    outside = [
        check for check in checks if not any(window.covers(check.slot) for window in windows)
    ]

    if activation is None:
        return MonthlyAvailability(year, month, True, 0, 0, None, None)
    expected = _expected_minutes(activation, start, end, windows)
    if not outside:
        return MonthlyAvailability(year, month, True, expected, 0, None, None)

    correct = sum(1 for check in outside if check.available)
    availability = round(100.0 * correct / expected, 2)
    return MonthlyAvailability(
        year, month, False, expected, correct, availability, availability >= TARGET_PERCENT
    )
