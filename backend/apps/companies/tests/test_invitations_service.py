import pytest
from django.core.exceptions import ValidationError

from apps.accounts.tests.factories import make_user
from apps.companies.invitations import (
    AlreadyMemberError,
    CompanyNotFoundError,
    NotCompanyOwnerError,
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
def test_create_invitation_replaces_previous_pending_and_normalizes_locale() -> None:
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Este")

    first = create_invitation(owner, company.pk, email="invitado@example.com", locale="en")
    second = create_invitation(owner, company.pk, email="INVITADO@example.com", locale="pt-BR")

    first.invitation.refresh_from_db()
    assert first.invitation.status == CompanyInvitation.Status.REPLACED
    assert second.invitation.status == CompanyInvitation.Status.PENDING
    assert second.invitation.locale == "pt-BR"
    assert second.raw_token != first.raw_token
