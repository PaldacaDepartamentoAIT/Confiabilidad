from typing import Any

from django.utils import timezone

from apps.observability import engine, mailer
from apps.observability.journal import Journal
from apps.observability.models import OperationalEmailRequest, OperationalIncident

_KIND_BY_PREFIX = {
    "alert": OperationalEmailRequest.Kind.ALERT,
    "recovery": OperationalEmailRequest.Kind.RECOVERY,
}


def notify_evaluation(
    incident_key: str,
    evaluation: str,
    last_value: dict[str, Any] | None = None,
    journal: Journal | None = None,
) -> str:
    """Registra la evaluación en el motor y envía el correo en cada apertura
    o cierre; mientras el incidente sigue abierto no envía duplicados."""
    outcome = engine.register_evaluation(incident_key, evaluation, last_value)
    if outcome == engine.OPENED:
        row = OperationalIncident.objects.filter(
            incident_key=incident_key, state=OperationalIncident.State.OPEN
        ).first()
        if row is not None:
            _notify_row(row, "alert", journal)
    elif outcome == engine.CLOSED:
        row = OperationalIncident.objects.filter(
            incident_key=incident_key, state=OperationalIncident.State.CLOSED
        ).first()
        if row is not None:
            _notify_row(row, "recovery", journal)
    return outcome


def _notify_row(row: OperationalIncident, prefix: str, journal: Journal | None) -> None:
    now = timezone.now().isoformat()
    request, created = OperationalEmailRequest.objects.get_or_create(
        dedup_key=f"{prefix}:{row.pk}",
        defaults={
            "kind": _KIND_BY_PREFIX[prefix],
            "payload": {"incident_key": row.incident_key, "detected_at": now},
        },
    )
    if not created:
        return
    mailer.send_operational_email(request, journal)
    if prefix == "alert":
        row.alerted_at = timezone.now()
        row.save(update_fields=["alerted_at"])
    else:
        row.recovery_notified_at = timezone.now()
        row.save(update_fields=["recovery_notified_at"])
