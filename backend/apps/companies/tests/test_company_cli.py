from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.accounts.tests.factories import make_user
from apps.companies.models import Company, CompanyMembership


def _run(*args: str) -> str:
    out = StringIO()
    call_command("company", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_create_adds_owner_membership_and_show_prints_members() -> None:
    owner = make_user(email="owner@example.com")

    output = _run("create", "--email", owner.email, "--name", "Planta Norte")
    company = Company.objects.get(owner=owner)
    assert f"id={company.pk}" in output
    assert company.memberships.get().role == CompanyMembership.Role.OWNER

    shown = _run("show", "--id", str(company.pk))
    assert "name=Planta Norte" in shown
    assert "description: none" in shown
    assert "owner@example.com role=owner" in shown


@pytest.mark.django_db
def test_create_with_invalid_name_creates_nothing() -> None:
    owner = make_user()

    with pytest.raises(CommandError):
        _run("create", "--email", owner.email, "--name", "A" * 101)

    assert not Company.objects.exists()
    assert not CompanyMembership.objects.exists()


@pytest.mark.django_db
def test_list_by_email_shows_member_companies_with_role() -> None:
    owner = make_user(email="owner@example.com")
    other = make_user(email="other@example.com")
    _run("create", "--email", owner.email, "--name", "Beta")
    _run("create", "--email", owner.email, "--name", "Alfa")
    _run("create", "--email", other.email, "--name", "Ajena")

    lines = _run("list", "--email", owner.email).splitlines()

    assert len(lines) == 2
    assert "name=Alfa role=owner" in lines[0]
    assert "name=Beta role=owner" in lines[1]
    assert _run("list", "--email", "nobody@example.com").strip() == "none"


@pytest.mark.django_db
def test_show_unknown_company_fails() -> None:
    with pytest.raises(CommandError, match="Unknown company id"):
        _run("show", "--id", "999")


@pytest.mark.django_db
def test_create_with_description_and_show_prints_it() -> None:
    owner = make_user(email="owner@example.com")

    _run(
        "create",
        "--email",
        owner.email,
        "--name",
        "Planta Sur",
        "--description",
        "# Planta Sur\n\n- Linea 1",
    )
    company = Company.objects.get(owner=owner)

    shown = _run("show", "--id", str(company.pk))
    assert "name=Planta Sur" in shown
    assert "description: # Planta Sur" in shown


@pytest.mark.django_db
def test_create_with_too_long_description_fails_without_creating() -> None:
    owner = make_user(email="owner@example.com")

    with pytest.raises(CommandError):
        _run(
            "create",
            "--email",
            owner.email,
            "--name",
            "Planta Fallida",
            "--description",
            "A" * 5001,
        )

    assert not Company.objects.exists()
