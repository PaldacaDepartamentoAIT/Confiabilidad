import logging
import math
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import redis
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

_UTC = ZoneInfo("UTC")
_MINUTE_FORMAT = "%Y-%m-%dT%H:%M"
_SERIES_TTL_SECONDS = 600
_REDIS_TIMEOUT_SECONDS = 1.0
WINDOW_MINUTES = 5


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(
        settings.CACHE_URL,
        socket_connect_timeout=_REDIS_TIMEOUT_SECONDS,
        socket_timeout=_REDIS_TIMEOUT_SECONDS,
    )


def _minute_key(minute: str, suffix: str) -> str:
    return f"observability:metrics:{minute}:{suffix}"


def current_minute(now: datetime | None = None) -> str:
    """Clave de la serie del minuto UTC actual."""
    moment = now.astimezone(_UTC) if now is not None else timezone.now()
    return moment.strftime(_MINUTE_FORMAT)


def record_request(minute: str, is_error: bool) -> None:
    client = _redis_client()
    try:
        total_key = _minute_key(minute, "total")
        client.incr(total_key)
        client.expire(total_key, _SERIES_TTL_SECONDS)
        if is_error:
            errors_key = _minute_key(minute, "errors")
            client.incr(errors_key)
            client.expire(errors_key, _SERIES_TTL_SECONDS)
    finally:
        client.close()


def record_auth_latency(minute: str, seconds: float) -> None:
    client = _redis_client()
    try:
        key = _minute_key(minute, "auth")
        client.rpush(key, seconds)
        client.expire(key, _SERIES_TTL_SECONDS)
    finally:
        client.close()


def window_minutes(now: datetime | None = None) -> list[str]:
    """Claves de serie de la ventana móvil, de la más reciente a la más antigua."""
    moment = now.astimezone(_UTC) if now is not None else timezone.now()
    return [
        (moment - timedelta(minutes=offset)).strftime(_MINUTE_FORMAT)
        for offset in range(WINDOW_MINUTES)
    ]


def error_rate(now: datetime | None = None) -> tuple[int, int, float] | None:
    """(total, errores, tasa) de la ventana móvil; None si no hay datos."""
    client = _redis_client()
    try:
        total = 0
        errors = 0
        for minute in window_minutes(now):
            raw_total = client.get(_minute_key(minute, "total"))
            raw_errors = client.get(_minute_key(minute, "errors"))
            total += int(raw_total) if raw_total else 0
            errors += int(raw_errors) if raw_errors else 0
    finally:
        client.close()
    if total == 0:
        return None
    return total, errors, errors / total


def auth_p95(now: datetime | None = None) -> tuple[int, float] | None:
    """(muestras, p95 en segundos) con la regla de rango más próximo sobre
    todas las muestras de la ventana."""
    client = _redis_client()
    try:
        samples: list[float] = []
        for minute in window_minutes(now):
            raw_samples = client.lrange(_minute_key(minute, "auth"), 0, -1)
            samples.extend(float(value) for value in raw_samples)
    finally:
        client.close()
    if not samples:
        return None
    samples.sort()
    rank = math.ceil(0.95 * len(samples))
    return len(samples), samples[rank - 1]
