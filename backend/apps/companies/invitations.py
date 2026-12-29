import secrets
from dataclasses import dataclass
from typing import Any

from django.core.validators import validate_email
from django.db import transaction
from django.utils import timezone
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

    def __init__(self, message: Any | None = None) -> None:
        super().__init__(str(message or self.default_message))

    @property
    def default_message(self) -> Any:
        return _("Invitation operation failed.")


class CompanyNotFoundError(InvitationError):
    code = "company_not_found"

    @property
    def default_message(self) -> Any:
        return _("Organization not found.")


class NotCompanyOwnerError(InvitationError):
    code = "company_owner_required"

    @property
    def default_message(self) -> Any:
        return _("Only the organization owner can invite members.")


class AlreadyMemberError(InvitationError):
    code = "already_member"

    @property
    def default_message(self) -> Any:
        return _("This email already belongs to a member of the organization.")


class InvitationInvalidError(InvitationError):
    code = "invitation_invalid"

    @property
    def default_message(self) -> Any:
        return _("This invitation link is invalid or has expired.")


class InvitationEmailMismatchError(InvitationError):
    code = "invitation_email_mismatch"

    @property
    def default_message(self) -> Any:
        return _("This invitation was sent to a different email address.")


@dataclass(frozen=True)
class CreatedInvitation:
    invitation: CompanyInvitation
    raw_token: str


@dataclass(frozen=True)
class InvitationCheckResult:
    valid: bool
    company_id: int


@dataclass(frozen=True)
class AcceptedInvitation:
    company: Company
    membership: CompanyMembership
    already_member: bool


@transaction.atomic
def create_invitation(
    actor: Any,
    company_id: int,
    *,
    email: str,
    locale: str = "es",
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
        company=company,
        email__iexact=normalized_email,
        status=CompanyInvitation.Status.PENDING,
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


def check_invitation(raw_token: str) -> InvitationCheckResult:
    cleaned = raw_token.strip()
    if not cleaned:
        raise InvitationInvalidError()
    invitation = (
        CompanyInvitation.objects.filter(
            token_hash=invitation_token_hash(cleaned),
            status=CompanyInvitation.Status.PENDING,
            expires_at__gt=timezone.now(),
        )
        .only("company_id")
        .first()
    )
    if invitation is None:
        raise InvitationInvalidError()
    return InvitationCheckResult(valid=True, company_id=invitation.company_id)


@transaction.atomic
def accept_invitation(user: Any, raw_token: str) -> AcceptedInvitation:
    cleaned = raw_token.strip()
    if not cleaned:
        raise InvitationInvalidError()
    invitation = (
        CompanyInvitation.objects.select_for_update()
        .select_related("company")
        .filter(token_hash=invitation_token_hash(cleaned))
        .first()
    )
    if invitation is None or invitation.status == CompanyInvitation.Status.REPLACED:
        raise InvitationInvalidError()

    user_email = normalize_invitation_email(str(user.email))
    invite_email = normalize_invitation_email(invitation.email)

    if invitation.status == CompanyInvitation.Status.ACCEPTED:
        if user_email != invite_email:
            raise InvitationInvalidError()
        membership = CompanyMembership.objects.filter(company=invitation.company, user=user).first()
        if membership is None:
            raise InvitationInvalidError()
        return AcceptedInvitation(
            company=invitation.company,
            membership=membership,
            already_member=True,
        )

    if invitation.expires_at <= timezone.now():
        raise InvitationInvalidError()
    if user_email != invite_email:
        raise InvitationEmailMismatchError()

    existing = CompanyMembership.objects.filter(company=invitation.company, user=user).first()
    already_member = existing is not None
    membership = existing or CompanyMembership.objects.create(
        company=invitation.company,
        user=user,
        role=invitation.role,
    )
    invitation.status = CompanyInvitation.Status.ACCEPTED
    invitation.accepted_at = timezone.now()
    invitation.accepted_by = user
    invitation.save(update_fields=["status", "accepted_at", "accepted_by"])
    return AcceptedInvitation(
        company=invitation.company,
        membership=membership,
        already_member=already_member,
    )
