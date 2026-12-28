from importlib import import_module

import pytest
from django.apps import apps
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.tests.factories import make_user
from apps.companies.models import Company, CompanyMembership


@pytest.mark.django_db
def test_company_name_allows_100_chars_and_rejects_101() -> None:
    owner = make_user()
    company = Company.objects.create(name="A" * 100, owner=owner)
    assert len(company.name) == 100

    with pytest.raises(ValidationError):
        Company.objects.create(name="A" * 101, owner=owner)


@pytest.mark.django_db
def test_owner_membership_links_company_and_user() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Norte", owner=owner)

    membership = CompanyMembership.objects.create(
        company=company, user=owner, role=CompanyMembership.Role.OWNER
    )

    assert company.memberships.get() == membership
    assert owner.company_memberships.get() == membership
    assert membership.role == "owner"
    assert membership.created_at is not None


@pytest.mark.django_db
def test_membership_roles_cover_documented_roles() -> None:
    roles = {choice.value for choice in CompanyMembership.Role}
    assert roles == {"owner", "admin", "member"}


@pytest.mark.django_db
def test_membership_is_unique_per_company_and_user() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Sur", owner=owner)
    CompanyMembership.objects.create(company=company, user=owner, role=CompanyMembership.Role.OWNER)

    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyMembership.objects.create(
            company=company, user=owner, role=CompanyMembership.Role.MEMBER
        )


@pytest.mark.django_db
def test_company_delete_cascades_memberships() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Este", owner=owner)
    CompanyMembership.objects.create(company=company, user=owner, role=CompanyMembership.Role.OWNER)

    company.delete()

    assert not CompanyMembership.objects.filter(user=owner).exists()


@pytest.mark.django_db
def test_migration_creates_owner_memberships_for_existing_companies() -> None:
    migration = import_module("apps.companies.migrations.0002_company_membership")
    owner = make_user()
    other_owner = make_user()
    first = Company.objects.create(name="Previa Uno", owner=owner)
    second = Company.objects.create(name="Previa Dos", owner=other_owner)
    CompanyMembership.objects.all().delete()

    migration.create_owner_memberships(apps, None)

    assert first.memberships.get().user == owner
    assert first.memberships.get().role == CompanyMembership.Role.OWNER
    assert second.memberships.get().user == other_owner

    migration.create_owner_memberships(apps, None)
    assert CompanyMembership.objects.count() == 2


@pytest.mark.django_db
def test_company_description_strips_and_enforces_5000_limit() -> None:
    owner = make_user()
    company = Company.objects.create(
        name="Planta", owner=owner, description="  # Titulo\n\nTexto  "
    )
    assert company.description == "# Titulo\n\nTexto"

    empty = Company.objects.create(name="Sin Desc", owner=owner)
    assert empty.description == ""

    maxed = Company.objects.create(name="Max", owner=owner, description="A" * 5000)
    assert len(maxed.description) == 5000

    with pytest.raises(ValidationError):
        Company.objects.create(name="Excede", owner=owner, description="A" * 5001)
