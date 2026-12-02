import logging
import time

from django.core import mail
from django.utils import timezone

from apps.observability.journal import Journal
from apps.observability.models import OperationalEmailRequest
from apps.observability.recipients import current_recipients

logger = logging.getLogger(__name__)

_RETRY_DELAYS_SECONDS: tuple[int, ...] = (0, 5, 15)


def _body_for(request: OperationalEmailRequest) -> str:
    kind = request.get_kind_display()
    lines = [
        f"This is a {kind.lower()} email from the Confiabilidad observability system.",
        "",
    ]
    for key, value in sorted(request.payload.items()):
        lines.append(f"{key}: {value}")
    lines.append("")
    lines.append("If you received this email, the operational channel is working.")
    return "\n".join(lines)


def send_operational_email(
    request: OperationalEmailRequest, journal: Journal | None = None
) -> bool:
    recipients = current_recipients(journal)
    if not recipients:
        logger.warning("No operational recipients configured")
        request.status = OperationalEmailRequest.Status.FAILED
        request.attempts += 1
        request.completed_at = timezone.now()
        request.save(update_fields=["status", "attempts", "completed_at"])
        return False

    subject = f"[Confiabilidad] {request.get_kind_display()}"
    body = _body_for(request)

    for attempt, delay in enumerate(_RETRY_DELAYS_SECONDS, start=request.attempts + 1):
        if delay:
            time.sleep(delay)
        try:
            message = mail.EmailMessage(subject=subject, body=body, to=recipients)
            message.send()
            request.status = OperationalEmailRequest.Status.SENT
            request.attempts = attempt
            request.completed_at = timezone.now()
            request.save(update_fields=["status", "attempts", "completed_at"])
            return True
        except Exception:
            logger.warning("Operational email attempt %d failed", attempt, exc_info=True)
            request.attempts = attempt
            request.save(update_fields=["attempts"])

    request.status = OperationalEmailRequest.Status.FAILED
    request.completed_at = timezone.now()
    request.save(update_fields=["status", "attempts", "completed_at"])
    return False


def send_test_email() -> OperationalEmailRequest:
    request = OperationalEmailRequest.objects.create(
        dedup_key=f"test:{timezone.now().isoformat()}",
        kind=OperationalEmailRequest.Kind.TEST,
        payload={"sent_at": timezone.now().isoformat()},
    )
    send_operational_email(request)
    return request
