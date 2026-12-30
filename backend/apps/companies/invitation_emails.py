import logging

from celery import current_app
from django.conf import settings
from django.core.mail import EmailMessage
from django.utils import timezone

from apps.companies.models import (
    DEFAULT_INVITATION_EXPIRY_DAYS,
    CompanyInvitation,
)
from apps.core import fingerprints
from apps.emails import locales

logger = logging.getLogger(__name__)

DELIVER_INVITATION_TASK = "apps.companies.tasks.send_invitation_email"

_TEMPLATES: dict[str, tuple[str, str]] = {
    "es": (
        "Invitación a {company}",
        (
            "Has sido invitado a unirte a la organización {company}.\n\n"
            "Abre el siguiente enlace para aceptar la invitación:\n{link}\n\n"
            "Este enlace vence en {days} días."
        ),
    ),
    "pt-BR": (
        "Convite para {company}",
        (
            "Você foi convidado para participar da organização {company}.\n\n"
            "Abra o link a seguir para aceitar o convite:\n{link}\n\n"
            "Este link expira em {days} dias."
        ),
    ),
    "en": (
        "Invitation to {company}",
        (
            "You have been invited to join the organization {company}.\n\n"
            "Open the following link to accept the invitation:\n{link}\n\n"
            "This link expires in {days} days."
        ),
    ),
}


def invitation_link(raw_token: str) -> str:
    base = str(settings.FRONTEND_BASE_URL).rstrip("/")
    return f"{base}/companies/invite#{raw_token}"


def compose_invitation_email(*, locale: str, company_name: str, raw_token: str) -> tuple[str, str]:
    normalized_locale = locales.normalize(locale)
    subject_tpl, body_tpl = _TEMPLATES[normalized_locale]
    safe_company = " ".join(company_name.splitlines()).strip()
    days = int(getattr(settings, "COMPANY_INVITATION_EXPIRY_DAYS", DEFAULT_INVITATION_EXPIRY_DAYS))
    link = invitation_link(raw_token)
    return (
        subject_tpl.format(company=safe_company),
        body_tpl.format(company=safe_company, link=link, days=days),
    )


def queue_invitation_email(invitation_id: int, raw_token: str) -> None:
    try:
        current_app.send_task(DELIVER_INVITATION_TASK, args=[invitation_id, raw_token])
    except Exception:
        logger.warning("Could not queue invitation email %s.", invitation_id)


def deliver_invitation_email(invitation_id: int, raw_token: str) -> bool:
    invitation = (
        CompanyInvitation.objects.select_related("company").filter(pk=invitation_id).first()
    )
    if (
        invitation is None
        or invitation.status != CompanyInvitation.Status.PENDING
        or invitation.expires_at <= timezone.now()
        or not fingerprints.code_matches(
            "company_invitation", "token", raw_token, invitation.token_hash
        )
    ):
        return False

    subject, body = compose_invitation_email(
        locale=invitation.locale,
        company_name=invitation.company.name,
        raw_token=raw_token,
    )
    EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [invitation.email]).send()
    return True
