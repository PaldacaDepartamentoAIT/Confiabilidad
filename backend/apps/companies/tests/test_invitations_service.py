from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.accounts.tests.factories import make_user
from apps.companies.invitations import (
    AlreadyMemberError,
    CompanyNotFoundError,
    InvitationEmailMismatchError,
    InvitationInvalidError,
    NotCompanyOwnerError,
    accept_invitation,
    check_invitation,
    create_invitation,
)
from apps.companies.models import CompanyInvitation, CompanyMembership
from apps.companies.services import create_company


@pytest.mark.django_db
def test_only_owner_can_create_invitation_and_non_members_get_not_found() -> None:
    owner = make_user(email="owner@example.com")
    member = make_user(email="member@example.com")
    outsider = make_user(email="outsider@example.com")
    company = create_company(owner, name="Planta Norte")
    CompanyMembership.objects.create(
        company=company, user=member, role=CompanyMembership.Role.MEMBER
    )

    with pytest.raises(NotCompanyOwnerError):
        create_invitation(member, company.pk, email="nuevo@example.com")

    with pytest.raises(CompanyNotFoundError):
        create_invitation(outsider, company.pk, email="nuevo@example.com")

    with pytest.raises(CompanyNotFoundError):
        create_invitation(owner, 999999, email="nuevo@example.com")


@pytest.mark.django_db
def test_create_invitation_rejects_invalid_email_and_existing_members() -> None:
    owner = make_user(email="owner@example.com")
    existing = make_user(email="member@example.com")
    company = create_company(owner, name="Planta Sur")
    CompanyMembership.objects.create(
        company=company, user=existing, role=CompanyMembership.Role.ADMIN
    )

    with pytest.raises(ValidationError):
        create_invitation(owner, company.pk, email="not-an-email")

    with pytest.raises(AlreadyMemberError):
        create_invitation(owner, company.pk, email="OWNER@EXAMPLE.COM")

    with pytest.raises(AlreadyMemberError):
        create_invitation(owner, company.pk, email="Member@Example.com")

    assert CompanyInvitation.objects.count() == 0


@pytest.mark.django_db
def test_create_invitation_replaces_previous_pending_and_check_validates_without_leaking() -> None:
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Este")

    first = create_invitation(owner, company.pk, email="invitado@example.com", locale="en")
    second = create_invitation(owner, company.pk, email="INVITADO@example.com", locale="pt-BR")

    first.invitation.refresh_from_db()
    assert first.invitation.status == CompanyInvitation.Status.REPLACED
    assert second.invitation.status == CompanyInvitation.Status.PENDING
    assert second.invitation.locale == "pt-BR"
    assert second.raw_token != first.raw_token

    with pytest.raises(InvitationInvalidError):
        check_invitation(first.raw_token)

    checked = check_invitation(second.raw_token)
    assert checked.valid is True
    assert checked.company_id == company.pk

    with pytest.raises(InvitationInvalidError):
        check_invitation("   ")

    with pytest.raises(InvitationInvalidError):
        check_invitation("unknown-token")


@pytest.mark.django_db
def test_check_and_accept_reject_expired_and_replaced_invitations() -> None:
    owner = make_user(email="owner@example.com")
    invited = make_user(email="invitado@example.com")
    company = create_company(owner, name="Planta Oeste")
    created = create_invitation(owner, company.pk, email="invitado@example.com")

    created.invitation.expires_at = timezone.now() - timedelta(minutes=1)
    created.invitation.save(update_fields=["expires_at"])

    with pytest.raises(InvitationInvalidError):
        check_invitation(created.raw_token)

    with pytest.raises(InvitationInvalidError):
        accept_invitation(invited, created.raw_token)


@pytest.mark.django_db
def test_accept_invitation_adds_member_is_idempotent_for_same_user_and_rejects_mismatch() -> None:
    owner = make_user(email="owner@example.com")
    invited = make_user(email="Invitado@Example.com")
    other = make_user(email="otro@example.com")
    company = create_company(owner, name="Planta Centro")
    created = create_invitation(owner, company.pk, email="invitado@example.com")

    with pytest.raises(InvitationEmailMismatchError):
        accept_invitation(other, created.raw_token)

    accepted = accept_invitation(invited, created.raw_token)
    assert accepted.company.pk == company.pk
    assert accepted.membership.role == CompanyMembership.Role.MEMBER
    assert accepted.already_member is False

    created.invitation.refresh_from_db()
    assert created.invitation.status == CompanyInvitation.Status.ACCEPTED
    assert created.invitation.accepted_by_id == invited.pk
    assert created.invitation.accepted_at is not None

    with pytest.raises(InvitationInvalidError):
        check_invitation(created.raw_token)

    # Reabrir el enlace aceptado siendo ya miembro devuelve éxito sin duplicar membresía (RF-008).
    reopened = accept_invitation(invited, created.raw_token)
    assert reopened.company.pk == company.pk
    assert reopened.already_member is True
    assert CompanyMembership.objects.filter(company=company, user=invited).count() == 1

    # Otro usuario con un token ya consumido recibe enlace inválido sin revelar correo (RF-011).
    with pytest.raises(InvitationInvalidError):
        accept_invitation(other, created.raw_token)

    # Si dejó de ser miembro después de aceptar, el enlace ya consumido es inválido (RF-011).
    CompanyMembership.objects.filter(company=company, user=invited).delete()
    with pytest.raises(InvitationInvalidError):
        accept_invitation(invited, created.raw_token)
