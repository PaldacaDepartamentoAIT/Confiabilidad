from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.tests.factories import make_user
from apps.companies.models import CompanyMembership
from apps.companies.services import create_company


def _run(*args: str) -> str:
    out = StringIO()
    call_command("company", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_cli_invite_check_and_accept_roundtrip() -> None:
    owner = make_user(email="owner@example.com")
    invited = make_user(email="invitado@example.com")
    company = create_company(owner, name="Planta Norte")

    invite_out = _run(
        "invite",
        "--company-id",
        str(company.pk),
        "--owner",
        owner.email,
        "--email",
        invited.email,
    )
    assert f"company_id={company.pk}" in invite_out
    assert f"email={invited.email}" in invite_out
    token = [part.split("=", 1)[1] for part in invite_out.split() if part.startswith("token=")][0]

    check_out = _run("check-invite", "--token", token)
    assert f"valid=true company_id={company.pk}" in check_out

    accept_out = _run("accept-invite", "--token", token, "--email", invited.email)
    assert f"company_id={company.pk}" in accept_out
    assert "role=member" in accept_out
    assert "already_member=false" in accept_out

    shown = _run("show", "--id", str(company.pk))
    assert f"{invited.email} role=member" in shown


@pytest.mark.django_db
def test_cli_invite_rejects_non_owner_and_existing_member() -> None:
    owner = make_user(email="owner@example.com")
    member = make_user(email="member@example.com")
    company = create_company(owner, name="Planta Sur")
    CompanyMembership.objects.create(
        company=company, user=member, role=CompanyMembership.Role.MEMBER
    )

    with pytest.raises(CommandError):
        _run(
            "invite",
            "--company-id",
            str(company.pk),
            "--owner",
            member.email,
            "--email",
            "nuevo@example.com",
        )

    with pytest.raises(CommandError):
        _run(
            "invite",
            "--company-id",
            str(company.pk),
            "--owner",
            owner.email,
            "--email",
            member.email,
        )


@pytest.mark.django_db
def test_cli_check_and_accept_reject_invalid_token_and_email_mismatch() -> None:
    owner = make_user(email="owner@example.com")
    other = make_user(email="other@example.com")
    company = create_company(owner, name="Planta Este")
    invite_out = _run(
        "invite",
        "--company-id",
        str(company.pk),
        "--owner",
        owner.email,
        "--email",
        "invitado@example.com",
    )
    token = [part.split("=", 1)[1] for part in invite_out.split() if part.startswith("token=")][0]

    with pytest.raises(CommandError):
        _run("check-invite", "--token", "token-invalido")

    with pytest.raises(CommandError):
        _run("accept-invite", "--token", token, "--email", other.email)

    with pytest.raises(CommandError):
        _run("accept-invite", "--token", token, "--email", "noexiste@example.com")
