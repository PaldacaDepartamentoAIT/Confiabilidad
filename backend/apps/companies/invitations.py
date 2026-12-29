import secrets
from dataclasses import dataclass
from typing import Any

from django.core.validators import validate_email
from django.db import transaction
from django.utils.translation import gettext_lazy as _

from apps.companies.models import (
    Company,
    CompanyInvitation,
    CompanyMembership,
    default_invitation_expiry,
    invitation_token_hash,
    normalize_invitation_email,
)
from apps.emails import locales


class InvitationError(Exception):
    code = "invitation_error"
    default_message: Any = _("Invitation operation failed.")

    def __init__(self, message: Any | None = None) -> None:
        super().__init__(str(message or self.default_message))


class CompanyNotFoundError(InvitationError):
    code = "company_not_found"
    default_message = _("Organization not found.")


class NotCompanyOwnerError(InvitationError):
    code = "company_owner_required"
    default_message = _("Only the organization owner can invite members.")


class AlreadyMemberError(InvitationError):
    code = "already_member"
    default_message = _("This email already belongs to a member of the organization.")


@dataclass(frozen=True)
class CreatedInvitation:
    invitation: CompanyInvitation
    raw_token: str


@transaction.atomic
def create_invitation(
    actor: Any, company_id: int, *, email: str, locale: str = "es"
) -> CreatedInvitation:
    cleaned_email = email.strip()
    validate_email(cleaned_email)
    normalized_email = normalize_invitation_email(cleaned_email)

    company = Company.objects.select_for_update().filter(pk=company_id).first()
    if (
        company is None
        or not CompanyMembership.objects.filter(company=company, user=actor).exists()
    ):
        raise CompanyNotFoundError()
    if company.owner_id != actor.pk:
        raise NotCompanyOwnerError()
    if CompanyMembership.objects.filter(
        company=company, user__email__iexact=normalized_email
    ).exists():
        raise AlreadyMemberError()

    CompanyInvitation.objects.select_for_update().filter(
        company=company, email__iexact=normalized_email, status=CompanyInvitation.Status.PENDING
    ).update(status=CompanyInvitation.Status.REPLACED)

    raw_token = secrets.token_urlsafe(32)
    invitation = CompanyInvitation.objects.create(
        company=company,
        invited_by=actor,
        email=normalized_email,
        role=CompanyMembership.Role.MEMBER,
        token_hash=invitation_token_hash(raw_token),
        locale=locales.normalize(locale),
        expires_at=default_invitation_expiry(),
    )
    return CreatedInvitation(invitation=invitation, raw_token=raw_token)
