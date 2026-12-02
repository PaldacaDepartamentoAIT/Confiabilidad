from typing import Any

from django.utils import timezone

from apps.observability.models import OperationalIncident

BREACH = "breach"
HEALTHY = "healthy"
UNKNOWN = "unknown"

OPENED = "opened"
CLOSED = "closed"
UPDATED = "updated"
UNCHANGED = "unchanged"

HEALTHY_TO_CLOSE = 3

_BREACHES_TO_OPEN: dict[str, int] = {
    "database": 1,
    "cache": 1,
    "queue": 1,
    "api_error_rate": 5,
    "auth_latency": 5,
    "email_failures": 1,
    "task_backlog": 10,
}

_DEPENDENCY_KEYS = {"database", "cache", "queue"}


def _category_for(incident_key: str) -> str:
    if incident_key in _DEPENDENCY_KEYS:
        return OperationalIncident.Category.DEPENDENCY
    return OperationalIncident.Category.METRIC


def _row_in_state(incident_key: str, state: str) -> OperationalIncident | None:
    return OperationalIncident.objects.filter(incident_key=incident_key, state=state).first()


def register_evaluation(
    incident_key: str,
    evaluation: str,
    last_value: dict[str, Any] | None = None,
) -> str:
    """Registra una evaluación y devuelve opened/closed/updated/unchanged."""
    threshold = _BREACHES_TO_OPEN[incident_key]
    now = timezone.now()
    open_row = _row_in_state(incident_key, OperationalIncident.State.OPEN)

    if evaluation == BREACH:
        row = open_row
        if row is None:
            row = _row_in_state(incident_key, OperationalIncident.State.PENDING)
        if row is None:
            row = OperationalIncident.objects.create(
                incident_key=incident_key,
                category=_category_for(incident_key),
                state=OperationalIncident.State.PENDING,
            )
        row.breach_streak += 1
        row.healthy_streak = 0
        if last_value is not None:
            row.last_value = last_value
        outcome = UPDATED
        if row.state != OperationalIncident.State.OPEN and row.breach_streak >= threshold:
            row.state = OperationalIncident.State.OPEN
            row.opened_at = now
            outcome = OPENED
        row.save()
        return outcome

    if evaluation == HEALTHY:
        if open_row is None:
            carrier = _row_in_state(incident_key, OperationalIncident.State.PENDING)
            if carrier is None:
                return UNCHANGED
            carrier.breach_streak = 0
            carrier.save()
            return UPDATED
        open_row.breach_streak = 0
        open_row.healthy_streak += 1
        if last_value is not None:
            open_row.last_value = last_value
        if open_row.healthy_streak >= HEALTHY_TO_CLOSE:
            open_row.state = OperationalIncident.State.CLOSED
            open_row.closed_at = now
            open_row.save()
            return CLOSED
        open_row.save()
        return UPDATED

    # evaluation == UNKNOWN: rompe la racha de incumplimiento sin avanzar la
    # de recuperación.
    row = open_row
    if row is None:
        row = _row_in_state(incident_key, OperationalIncident.State.PENDING)
    if row is None:
        return UNCHANGED
    row.breach_streak = 0
    if last_value is not None:
        row.last_value = last_value
    row.save()
    return UPDATED
