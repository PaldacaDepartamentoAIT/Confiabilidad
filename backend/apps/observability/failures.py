import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db.models import Count
from django.utils import timezone

from apps.observability import metrics
from apps.observability.models import EmailFailureEvent

logger = logging.getLogger(__name__)

_UTC = ZoneInfo("UTC")


def record_failure(origin: str, error_type: str) -> None:
    """Punto público de registro de fallos definitivos de correo; nunca rompe
    el flujo que lo llama."""
    try:
        EmailFailureEvent.objects.create(origin=origin, error_type=error_type)
    except Exception:
        logger.warning("Failed to record the email failure event", exc_info=True)


def email_failure_summary(now: datetime | None = None) -> tuple[int, dict[str, int]]:
    """(total, desglose por origen) de los fallos definitivos dentro de la
    ventana móvil de cinco minutos."""
    moment = now.astimezone(_UTC) if now is not None else timezone.now()
    start = moment - timedelta(minutes=metrics.WINDOW_MINUTES)
    events = EmailFailureEvent.objects.filter(failed_at__gte=start)
    by_origin = {
        row["origin"]: row["count"]
        for row in events.values("origin").annotate(count=Count("origin"))
    }
    return events.count(), by_origin
