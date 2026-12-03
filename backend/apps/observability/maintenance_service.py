from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from apps.observability.models import MaintenanceWindow

_ANNOUNCEMENT_LEAD = timedelta(hours=24)

END_NOT_AFTER_START = "end_not_after_start"
INSUFFICIENT_LEAD = "insufficient_lead"
INVALID_TIME_ZONE = "invalid_time_zone"
ALREADY_SCHEDULED = "already_scheduled"
WINDOW_NOT_EDITABLE = "window_not_editable"


class MaintenanceRejected(Exception):
    """Rechazo de una operación de mantenimiento con su código estable."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _validate(start_at: datetime, end_at: datetime, time_zone: str, now: datetime) -> None:
    if end_at <= start_at:
        raise MaintenanceRejected(END_NOT_AFTER_START)
    try:
        ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise MaintenanceRejected(INVALID_TIME_ZONE) from None
    if start_at < now + _ANNOUNCEMENT_LEAD:
        raise MaintenanceRejected(INSUFFICIENT_LEAD)


def _ensure_editable(window: MaintenanceWindow, now: datetime) -> None:
    if window.status != MaintenanceWindow.Status.SCHEDULED:
        raise MaintenanceRejected(WINDOW_NOT_EDITABLE)
    if window.start_at <= now:
        raise MaintenanceRejected(WINDOW_NOT_EDITABLE)


def scheduled_window() -> MaintenanceWindow | None:
    return MaintenanceWindow.objects.filter(status=MaintenanceWindow.Status.SCHEDULED).first()


def schedule_window(
    *, start_at: datetime, end_at: datetime, time_zone: str, now: datetime | None = None
) -> MaintenanceWindow:
    moment = now if now is not None else timezone.now()
    _validate(start_at, end_at, time_zone, moment)
    if scheduled_window() is not None:
        raise MaintenanceRejected(ALREADY_SCHEDULED)
    return MaintenanceWindow.objects.create(
        start_at=start_at,
        end_at=end_at,
        time_zone=time_zone,
        status=MaintenanceWindow.Status.SCHEDULED,
        announced_at=moment,
    )


def modify_window(
    window: MaintenanceWindow,
    *,
    start_at: datetime,
    end_at: datetime,
    time_zone: str,
    now: datetime | None = None,
) -> MaintenanceWindow:
    moment = now if now is not None else timezone.now()
    _ensure_editable(window, moment)
    _validate(start_at, end_at, time_zone, moment)
    window.start_at = start_at
    window.end_at = end_at
    window.time_zone = time_zone
    window.announced_at = moment
    window.save(update_fields=["start_at", "end_at", "time_zone", "announced_at", "updated_at"])
    return window


def cancel_window(window: MaintenanceWindow, *, now: datetime | None = None) -> MaintenanceWindow:
    moment = now if now is not None else timezone.now()
    _ensure_editable(window, moment)
    window.status = MaintenanceWindow.Status.CANCELLED
    window.cancelled_at = moment
    window.save(update_fields=["status", "cancelled_at", "updated_at"])
    return window
