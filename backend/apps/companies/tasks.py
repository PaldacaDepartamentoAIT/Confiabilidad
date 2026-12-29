import logging
from typing import Any

from celery import shared_task

from apps.companies.invitation_emails import DELIVER_INVITATION_TASK, deliver_invitation_email
from apps.emails.errors import Failure, classify

logger = logging.getLogger(__name__)


@shared_task(bind=True, name=DELIVER_INVITATION_TASK, max_retries=5)  # type: ignore[untyped-decorator]
def send_invitation_email(self: Any, invitation_id: int, raw_token: str) -> bool:
    try:
        return deliver_invitation_email(invitation_id, raw_token)
    except Exception as error:
        safe_detail = str(error).replace(raw_token, "[token]")
        if classify(error) is Failure.PERMANENT:
            logger.warning(
                "Invitation %s delivery rejected permanently: %s", invitation_id, safe_detail
            )
            return False
        countdown = min(30 * (1 << int(self.request.retries)), 900)
        logger.info(
            "Invitation %s delivery failed temporarily; retrying in %ss.",
            invitation_id,
            countdown,
        )
        raise self.retry(exc=error, countdown=countdown) from error
