import json
import logging
import urllib.error
import urllib.request
from typing import Any
from zoneinfo import ZoneInfo

from django.utils import timezone

from apps.observability import engine, maintenance_service, metric_alerts, notifications
from apps.observability.journal import Journal
from apps.observability.models import HealthCheckResult

logger = logging.getLogger(__name__)

HTTP_TIMEOUT_SECONDS = 5


def probe_status(url: str, token: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            body = json.loads(response.read())
            return {
                "http_status": response.status,
                "available": response.status == 200,
                "database_status": body.get("dependencies", {}).get("database", "unknown"),
                "cache_status": body.get("dependencies", {}).get("cache", "unknown"),
                "queue_status": body.get("dependencies", {}).get("queue", "unknown"),
                "failure_kind": "",
            }
    except urllib.error.HTTPError as error:
        try:
            body = json.loads(error.read())
        except Exception:
            body = {}
        return {
            "http_status": error.code,
            "available": False,
            "database_status": body.get("dependencies", {}).get("database", "unknown"),
            "cache_status": body.get("dependencies", {}).get("cache", "unknown"),
            "queue_status": body.get("dependencies", {}).get("queue", "unknown"),
            "failure_kind": "http_error",
        }
    except Exception as error:
        logger.warning("Observability probe failed: %s", type(error).__name__)
        return {
            "http_status": None,
            "available": False,
            "database_status": "unknown",
            "cache_status": "unknown",
            "queue_status": "unknown",
            "failure_kind": type(error).__name__.lower(),
        }


def _current_slot() -> str:
    utc = ZoneInfo("UTC")
    now = timezone.now().astimezone(utc).replace(second=0, microsecond=0)
    return now.isoformat()


def run_check(journal: Journal, url: str, token: str) -> dict[str, Any]:
    result = probe_status(url, token)
    journal.record(slot=_current_slot(), failure_kind=result.pop("failure_kind", ""), **result)
    return result


def sync_to_postgres(journal: Journal) -> int:
    entries = journal.unsynced()
    synced_ids: list[int] = []
    for entry in entries:
        try:
            HealthCheckResult.objects.update_or_create(
                slot=entry["slot"],
                defaults={
                    "http_status": entry["http_status"],
                    "available": bool(entry["available"]),
                    "database_status": entry["database_status"],
                    "cache_status": entry["cache_status"],
                    "queue_status": entry["queue_status"],
                    "failure_kind": entry["failure_kind"],
                },
            )
            synced_ids.append(entry["journal_id"])
        except Exception:
            logger.warning("Failed to sync health check to PostgreSQL", exc_info=True)
            break
    if synced_ids:
        journal.mark_synced(synced_ids)
    return len(synced_ids)


def evaluations_from_probe(probe: dict[str, Any]) -> dict[str, str]:
    """Convierte el estado de cada dependencia en una evaluación del motor."""
    evaluations: dict[str, str] = {}
    for key in ("database", "cache", "queue"):
        status = probe.get(f"{key}_status")
        if status == "up":
            evaluations[key] = engine.HEALTHY
        elif status == "down":
            evaluations[key] = engine.BREACH
        else:
            evaluations[key] = engine.UNKNOWN
    return evaluations


def run_cycle(journal: Journal, url: str, token: str) -> dict[str, Any]:
    """Un ciclo completo del monitor: sonda, diario, sincronización,
    transiciones de mantenimiento e incidencias con su notificación."""
    result = run_check(journal, url, token)
    synced = sync_to_postgres(journal)
    maintenance_service.transition_windows()
    evaluations = evaluations_from_probe(result)
    evaluations["api_error_rate"] = metric_alerts.evaluate_api_error_rate()
    evaluations["auth_latency"] = metric_alerts.evaluate_auth_latency()
    evaluations["email_failures"] = metric_alerts.evaluate_email_failures()
    evaluations["task_backlog"] = metric_alerts.evaluate_task_backlog()
    for key, evaluation in evaluations.items():
        try:
            notifications.notify_evaluation(key, evaluation, journal=journal)
        except Exception:
            logger.warning("Incident notification failed for %s", key, exc_info=True)
    return {
        "available": result["available"],
        "http_status": result["http_status"],
        "synced": synced,
    }
