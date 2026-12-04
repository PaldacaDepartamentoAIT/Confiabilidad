from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from apps.observability import mailer
from apps.observability.models import MaintenanceWindow, OperationalEmailRequest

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


def _announce(window: MaintenanceWindow, prefix: str, payload: dict[str, str]) -> None:
    """Comunicación operativa deduplicada por ventana y estado anunciado."""
    request, created = OperationalEmailRequest.objects.get_or_create(
        dedup_key=f"{prefix}:{window.pk}",
        defaults={"kind": OperationalEmailRequest.Kind.MAINTENANCE, "payload": payload},
    )
    if not created:
        return
    mailer.send_operational_email(request)


def _window_dates(window: MaintenanceWindow) -> dict[str, str]:
    return {
        "start_at": window.start_at.isoformat(),
        "end_at": window.end_at.isoformat(),
        "time_zone": window.time_zone,
    }


def schedule_window(
    *, start_at: datetime, end_at: datetime, time_zone: str, now: datetime | None = None
) -> MaintenanceWindow:
    moment = now if now is not None else timezone.now()
    _validate(start_at, end_at, time_zone, moment)
    if scheduled_window() is not None:
        raise MaintenanceRejected(ALREADY_SCHEDULED)
    window = MaintenanceWindow.objects.create(
        start_at=start_at,
        end_at=end_at,
        time_zone=time_zone,
        status=MaintenanceWindow.Status.SCHEDULED,
        announced_at=moment,
    )
    _announce(window, "maintenance-announced", _window_dates(window))
    return window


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
    _announce(window, "maintenance-rescheduled", _window_dates(window))
    return window


def cancel_window(window: MaintenanceWindow, *, now: datetime | None = None) -> MaintenanceWindow:
    moment = now if now is not None else timezone.now()
    _ensure_editable(window, moment)
    window.status = MaintenanceWindow.Status.CANCELLED
    window.cancelled_at = moment
    window.save(update_fields=["status", "cancelled_at", "updated_at"])
    payload = {"status": MaintenanceWindow.Status.CANCELLED, **_window_dates(window)}
    _announce(window, "maintenance-cancelled", payload)
    return window


def transition_windows(now: datetime | None = None) -> None:
    """Pasa la ventana a activa cuando llega su inicio y a completada cuando
    pasa su fin; no silencia incidentes ni recuperaciones (RF-019)."""
    moment = now if now is not None else timezone.now()
    MaintenanceWindow.objects.filter(
        status=MaintenanceWindow.Status.SCHEDULED, start_at__lte=moment, end_at__gt=moment
    ).update(status=MaintenanceWindow.Status.ACTIVE)
    MaintenanceWindow.objects.filter(
        status__in=[MaintenanceWindow.Status.SCHEDULED, MaintenanceWindow.Status.ACTIVE],
        end_at__lte=moment,
    ).update(status=MaintenanceWindow.Status.COMPLETED)
