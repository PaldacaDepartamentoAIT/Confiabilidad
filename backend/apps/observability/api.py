import logging
import secrets
from datetime import datetime
from typing import Any

import redis
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import connections
from django.http import HttpRequest, JsonResponse
from django.utils import timezone
from rest_framework.authentication import SessionAuthentication
from rest_framework.parsers import JSONParser
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.observability import availability, failures, inventory, mailer, metrics, recipients
from apps.observability.maintenance_service import (
    MaintenanceRejected,
    cancel_window,
    modify_window,
    schedule_window,
    scheduled_window,
)
from apps.observability.models import (
    MaintenanceWindow,
    OperationalEmailRequest,
    OperationalRecipient,
)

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
    dependencies = {name: "up" if available else "down" for name, available in results.items()}
    available = all(results.values())
    return JsonResponse(
        {
            "status": "available" if available else "unavailable",
            "dependencies": dependencies,
        },
        status=200 if available else 503,
    )


class IsSuperuser(BasePermission):
    def has_permission(self, request: Request, view: Any) -> bool:
        user = getattr(request, "user", None)
        return bool(
            user
            and getattr(user, "is_authenticated", False)
            and getattr(user, "is_superuser", False)
        )


class RecipientListCreateView(APIView):
    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]
    parser_classes = [JSONParser]

    def get(self, request: Request) -> Response:
        recipients = OperationalRecipient.objects.all()
        return Response(
            {
                "recipients": [
                    {"id": recipient.pk, "email": recipient.email} for recipient in recipients
                ]
            }
        )

    def post(self, request: Request) -> Response:
        body = request.data
        if not isinstance(body, dict) or not isinstance(body.get("email"), str):
            return Response({"code": "invalid_body"}, status=400)
        email = body["email"].strip().lower()
        try:
            validate_email(email)
        except ValidationError:
            return Response({"code": "invalid_email"}, status=400)
        _, created = OperationalRecipient.objects.get_or_create(email=email)
        if not created:
            return Response({"code": "already_exists"}, status=409)
        recipient = OperationalRecipient.objects.get(email=email)
        recipients.update_redis_copy(recipients.from_database())
        return Response({"id": recipient.pk, "email": recipient.email}, status=201)


class RecipientDeleteView(APIView):
    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]

    def delete(self, request: Request, pk: int) -> Response:
        deleted, _ = OperationalRecipient.objects.filter(pk=pk).delete()
        if deleted == 0:
            return Response({"code": "not_found"}, status=404)
        recipients.update_redis_copy(recipients.from_database())
        return Response(status=204)


class TestEmailView(APIView):
    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]

    def post(self, request: Request) -> Response:
        email_request = mailer.send_test_email()
        if email_request.status == OperationalEmailRequest.Status.SENT:
            return Response({"status": "sent"}, status=200)
        return Response({"status": "failed", "code": "send_failed"}, status=502)


class AvailabilityView(APIView):
    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]

    def get(self, request: Request) -> Response:
        raw: str | None = request.query_params.get("month")
        resolved = availability.resolve_month(raw)
        if resolved is None:
            return Response({"code": "invalid_month"}, status=400)
        result = availability.monthly_availability(*resolved)
        return Response(availability.payload(result))


class MetricsView(APIView):
    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]

    def get(self, request: Request) -> Response:
        try:
            rate = metrics.error_rate()
            latency = metrics.auth_p95()
            email_total, by_origin = failures.email_failure_summary()
            unfinished = inventory.unfinished_count()
        except Exception:
            logger.warning("Metrics aggregation failed", exc_info=True)
            return Response({"code": "metrics_unavailable"}, status=503)
        totals, errors, api_rate = rate if rate is not None else (0, 0, None)
        samples, p95 = latency if latency is not None else (0, None)
        return Response(
            {
                "window_minutes": metrics.WINDOW_MINUTES,
                "totals": totals,
                "errors": errors,
                "rate": api_rate,
                "samples": samples,
                "p95": p95,
                "email_failures": {"total": email_total, "by_origin": by_origin},
                "unfinished_tasks": unfinished,
            }
        )


def _window_payload(window: MaintenanceWindow) -> dict[str, Any]:
    return {
        "id": window.pk,
        "start_at": window.start_at.isoformat(),
        "end_at": window.end_at.isoformat(),
        "time_zone": window.time_zone,
        "status": window.status,
    }


class MaintenanceView(APIView):
    """La única ventana futura: consulta, alta, edición y cancelación."""

    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsSuperuser]
    parser_classes = [JSONParser]

    def get(self, request: Request) -> Response:
        window = scheduled_window()
        if window is None:
            return Response({"window": None})
        return Response({"window": _window_payload(window)})

    def post(self, request: Request) -> Response:
        fields = _window_fields(request)
        if fields is None:
            return Response({"code": "invalid_body"}, status=400)
        try:
            window = schedule_window(**fields)
        except MaintenanceRejected as error:
            return Response({"code": error.code}, status=400)
        return Response({"window": _window_payload(window)}, status=201)

    def patch(self, request: Request) -> Response:
        window = scheduled_window()
        if window is None:
            return Response({"code": "not_found"}, status=404)
        fields = _window_fields(request)
        if fields is None:
            return Response({"code": "invalid_body"}, status=400)
        try:
            modify_window(window, **fields)
        except MaintenanceRejected as error:
            return Response({"code": error.code}, status=400)
        return Response({"window": _window_payload(window)})

    def delete(self, request: Request) -> Response:
        window = scheduled_window()
        if window is None:
            return Response({"code": "not_found"}, status=404)
        try:
            cancel_window(window)
        except MaintenanceRejected as error:
            return Response({"code": error.code}, status=400)
        window.refresh_from_db()
        return Response({"window": _window_payload(window)})


def _window_fields(request: Request) -> dict[str, Any] | None:
    body = request.data
    if not isinstance(body, dict):
        return None
    try:
        start_at = datetime.fromisoformat(str(body["start_at"]))
        end_at = datetime.fromisoformat(str(body["end_at"]))
        time_zone = str(body["time_zone"])
    except (KeyError, TypeError, ValueError):
        return None
    return {"start_at": start_at, "end_at": end_at, "time_zone": time_zone}


class AccessView(APIView):
    """Si el usuario autenticado actual es superadministrador, para decidir
    qué entrada de navegación mostrar sin tocar `auth/session`."""

    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response({"is_superuser": bool(request.user.is_superuser)})


class NextMaintenanceView(APIView):
    """La próxima ventana, para el aviso de todos los usuarios autenticados."""

    authentication_classes: list[Any] = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        window = MaintenanceWindow.objects.filter(
            status=MaintenanceWindow.Status.SCHEDULED, start_at__gt=timezone.now()
        ).first()
        if window is None:
            return Response({"window": None})
        return Response({"window": _window_payload(window)})
