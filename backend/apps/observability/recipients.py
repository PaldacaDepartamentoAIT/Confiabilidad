import json
import logging

import redis
from django.conf import settings

from apps.observability.journal import Journal
from apps.observability.models import OperationalRecipient

logger = logging.getLogger(__name__)

_REDIS_KEY = "observability:recipients"
_REDIS_TIMEOUT_SECONDS = 1.0


def from_database() -> list[str]:
    return list(OperationalRecipient.objects.values_list("email", flat=True))


def bootstrap_emails() -> list[str]:
    return [email.strip().lower() for email in settings.MAINTENANCE_ALERT_EMAILS if email.strip()]


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        settings.CACHE_URL,
        socket_connect_timeout=_REDIS_TIMEOUT_SECONDS,
        socket_timeout=_REDIS_TIMEOUT_SECONDS,
    )


def update_redis_copy(emails: list[str]) -> None:
    """Refresca la copia Redis; su fallo no debe romper la operación principal."""
    try:
        client = _redis_client()
        client.set(_REDIS_KEY, json.dumps(emails))
    except Exception:
        logger.warning("Failed to update the Redis recipients copy", exc_info=True)


def _redis_copy() -> list[str] | None:
    try:
        client = _redis_client()
        raw = client.get(_REDIS_KEY)
    except Exception:
        logger.warning("Failed to read the Redis recipients copy", exc_info=True)
        return None
    if not raw:
        return None
    emails: list[str] = json.loads(raw)
    return emails


def current_recipients(journal: Journal | None = None) -> list[str]:
    """PostgreSQL, luego Redis, luego la copia local del monitor y, solo si
    nunca hubo ninguna, la lista de arranque del entorno."""
    try:
        emails = from_database()
    except Exception:
        logger.warning("Failed to read recipients from the database", exc_info=True)
        emails = None
    if emails is not None:
        if journal is not None and emails:
            journal.save_recipients(emails)
        return emails

    copy = _redis_copy()
    if copy is not None:
        return copy
    if journal is not None:
        local = journal.load_recipients()
        if local:
            return local
    return bootstrap_emails()
