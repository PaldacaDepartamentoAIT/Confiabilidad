import logging
from datetime import datetime

from apps.observability import engine, metrics

logger = logging.getLogger(__name__)

API_ERROR_MIN_REQUESTS = 20
API_ERROR_RATE_THRESHOLD = 0.05
AUTH_LATENCY_MIN_SAMPLES = 10
AUTH_LATENCY_SECONDS_THRESHOLD = 1.0


def evaluate_api_error_rate(now: datetime | None = None) -> str:
    """BREACH solo con muestra suficiente y tasa estrictamente superior al
    umbral; sin muestra (o con Redis caído) la métrica queda desconocida."""
    try:
        rate = metrics.error_rate(now)
    except Exception:
        logger.warning("API error rate evaluation failed", exc_info=True)
        return engine.UNKNOWN
    if rate is None:
        return engine.UNKNOWN
    totals, _errors, value = rate
    if totals < API_ERROR_MIN_REQUESTS:
        return engine.UNKNOWN
    if value > API_ERROR_RATE_THRESHOLD:
        return engine.BREACH
    return engine.HEALTHY


def evaluate_auth_latency(now: datetime | None = None) -> str:
    """BREACH solo con muestras suficientes y p95 estrictamente superior a
    un segundo; sin muestra (o con Redis caído) queda desconocida."""
    try:
        latency = metrics.auth_p95(now)
    except Exception:
        logger.warning("Auth latency evaluation failed", exc_info=True)
        return engine.UNKNOWN
    if latency is None:
        return engine.UNKNOWN
    samples, p95 = latency
    if samples < AUTH_LATENCY_MIN_SAMPLES:
        return engine.UNKNOWN
    if p95 > AUTH_LATENCY_SECONDS_THRESHOLD:
        return engine.BREACH
    return engine.HEALTHY
