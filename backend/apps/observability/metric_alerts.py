import logging
from datetime import datetime

from apps.observability import engine, metrics

logger = logging.getLogger(__name__)

API_ERROR_MIN_REQUESTS = 20
API_ERROR_RATE_THRESHOLD = 0.05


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
