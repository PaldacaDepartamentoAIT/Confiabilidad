import logging
import time
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

from apps.observability import metrics

logger = logging.getLogger(__name__)

_EXCLUDED_PREFIXES = ("/api/health/", "/api/observability/")
_AUTH_PREFIXES = (
    "/api/app/v1/registration",
    "/api/browser/v1/registration",
    "/api/app/v1/auth/",
    "/api/browser/v1/auth/",
    "/_allauth/",
)


class MetricsMiddleware:
    """Registra peticiones y latencias de autenticación; si el almacén de
    métricas falla, la operación de negocio sigue su curso."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        started = time.perf_counter()
        response = self.get_response(request)
        elapsed = time.perf_counter() - started
        self._register(request, response, elapsed)
        return response

    def _register(self, request: HttpRequest, response: HttpResponse, elapsed: float) -> None:
        if request.path.startswith(_EXCLUDED_PREFIXES):
            return
        try:
            minute = metrics.current_minute()
            metrics.record_request(minute, response.status_code >= 500)
            if request.path.startswith(_AUTH_PREFIXES):
                metrics.record_auth_latency(minute, elapsed)
        except Exception:
            logger.warning("Metrics registration failed", exc_info=True)
