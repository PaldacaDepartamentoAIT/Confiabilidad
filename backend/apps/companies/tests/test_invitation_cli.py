from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.tests.factories import make_user
from apps.companies.models import CompanyInvitation, CompanyMembership
from apps.companies.services import create_company


def _invite(company_id: int, owner: str, email: str) -> str:
    out = StringIO()
    call_command(
        "company",
        "invite",
        "--company-id",
        str(company_id),
        "--owner",
        owner,
        "--email",
        email,
        stdout=out,
    )
    return out.getvalue()


@pytest.mark.django_db
def test_cli_invite_creates_and_replaces_pending_invitation() -> None:
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Norte")
    first = _invite(company.pk, owner.email, "a@x.com")
    second = _invite(company.pk, owner.email, "a@x.com")

    assert f"company_id={company.pk}" in first and "email=a@x.com" in first and "token=" in first
    assert first != second
    assert CompanyInvitation.objects.filter(company=company, status="pending").count() == 1
    assert CompanyInvitation.objects.filter(company=company, status="replaced").count() == 1


@pytest.mark.django_db
def test_cli_invite_rejects_non_owner_existing_member_and_unknown_owner() -> None:
    owner = make_user(email="owner@example.com")
    member = make_user(email="member@example.com")
    company = create_company(owner, name="Planta Sur")
    CompanyMembership.objects.create(
        company=company, user=member, role=CompanyMembership.Role.MEMBER
    )

    for actor, target in [
        (member.email, "b@x.com"),
        (owner.email, member.email),
        ("no@x.com", "b@x.com"),
    ]:
        with pytest.raises(CommandError):
            _invite(company.pk, actor, target)
