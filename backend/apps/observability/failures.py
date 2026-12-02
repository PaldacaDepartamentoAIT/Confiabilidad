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
