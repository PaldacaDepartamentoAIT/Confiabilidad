import logging
import secrets

import redis
from django.conf import settings
from django.db import connections
from django.http import HttpRequest, JsonResponse

logger = logging.getLogger(__name__)

_REDIS_TIMEOUT_SECONDS = 1.0
_BEARER_PREFIX = "Bearer "


def check_database() -> bool:
    connection = connections["default"]
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() is not None
    except Exception:
        logger.warning("Database health check failed", exc_info=True)
        return False
    finally:
        connection.close_if_unusable_or_obsolete()


def check_cache() -> bool:
    client = redis.Redis.from_url(
        settings.CACHE_URL,
        socket_connect_timeout=_REDIS_TIMEOUT_SECONDS,
        socket_timeout=_REDIS_TIMEOUT_SECONDS,
    )
    probe = secrets.token_hex(16)
    key = f"observability:cache-probe:{probe}"
    try:
        client.set(key, probe, ex=5)
        value = client.get(key)
        client.delete(key)
        return value == probe.encode()
    except Exception:
        logger.warning("Cache health check failed", exc_info=True)
        return False
    finally:
        client.close()


def check_queue() -> bool:
    client = redis.Redis.from_url(
        settings.CELERY_BROKER_URL,
        socket_connect_timeout=_REDIS_TIMEOUT_SECONDS,
        socket_timeout=_REDIS_TIMEOUT_SECONDS,
    )
    try:
        return bool(client.ping())
    except Exception:
        logger.warning("Queue health check failed", exc_info=True)
        return False
    finally:
        client.close()


def _is_admin(user: object) -> bool:
    if not bool(getattr(user, "is_authenticated", False)):
        return False
    if not bool(getattr(user, "is_active", False)):
        return False
    return bool(getattr(user, "is_staff", False) or getattr(user, "is_superuser", False))


def _bearer_token(request: HttpRequest) -> str | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith(_BEARER_PREFIX):
        return None
    token = header[len(_BEARER_PREFIX) :].strip()
    return token or None


def _is_valid_monitor(request: HttpRequest) -> bool:
    expected = str(settings.OBSERVABILITY_MONITOR_TOKEN)
    if not expected:
        return False
    token = _bearer_token(request)
    return token is not None and secrets.compare_digest(token, expected)


def _error(code: str, http_status: int) -> JsonResponse:
    return JsonResponse({"code": code}, status=http_status)


def status_view(request: HttpRequest) -> JsonResponse:
    if not _is_valid_monitor(request) and _bearer_token(request) is not None:
        return _error("unauthenticated", 401)

    if not _is_valid_monitor(request):
        user = getattr(request, "user", None)
        if not _is_admin(user):
            if bool(getattr(user, "is_authenticated", False)):
                return _error("forbidden", 403)
            return _error("unauthenticated", 401)

    results = {
        "database": check_database(),
        "cache": check_cache(),
        "queue": check_queue(),
    }
    dependencies = {
        name: "up" if available else "down" for name, available in results.items()
    }
    available = all(results.values())
    return JsonResponse(
        {
            "status": "available" if available else "unavailable",
            "dependencies": dependencies,
        },
        status=200 if available else 503,
    )
