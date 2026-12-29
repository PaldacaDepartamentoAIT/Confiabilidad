from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.tests.factories import make_user
from apps.companies.models import CompanyInvitation, CompanyMembership
from apps.companies.services import create_company


def _run(*args: str) -> str:
    out = StringIO()
    call_command("company", *args, stdout=out)
    return out.getvalue()


def _invite(company_id: int, owner: str, email: str) -> str:
    return _run("invite", "--company-id", str(company_id), "--owner", owner, "--email", email)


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


@pytest.mark.django_db
def test_cli_check_and_accept_invite_roundtrip_and_errors() -> None:
    owner = make_user(email="owner@example.com")
    invited = make_user(email="invitado@example.com")
    other = make_user(email="otro@example.com")
    company = create_company(owner, name="Planta Centro")
    invite_out = _invite(company.pk, owner.email, invited.email)
    token = [p.split("=", 1)[1] for p in invite_out.split() if p.startswith("token=")][0]

    assert f"valid=true company_id={company.pk}" in _run("check-invite", "--token", token)

    accept_out = _run("accept-invite", "--token", token, "--email", invited.email)
    assert f"company_id={company.pk}" in accept_out
    assert "role=member" in accept_out and "already_member=false" in accept_out
    assert f"{invited.email} role=member" in _run("show", "--id", str(company.pk))

    reopen_out = _run("accept-invite", "--token", token, "--email", invited.email)
    assert "already_member=true" in reopen_out

    for args in [
        ("check-invite", "--token", "unknown-token"),
        ("accept-invite", "--token", token, "--email", other.email),
        ("accept-invite", "--token", token, "--email", "nobody@example.com"),
    ]:
        with pytest.raises(CommandError):
            _run(*args)
