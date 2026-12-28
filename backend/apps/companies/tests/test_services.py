import pytest
from django.core.exceptions import ValidationError

from apps.accounts.tests.factories import make_user
from apps.companies.models import Company, CompanyMembership
from apps.companies.services import (
    create_company,
    get_company_detail,
    is_member,
    list_companies,
)


@pytest.mark.django_db
def test_create_company_creates_owner_membership() -> None:
    user = make_user()

    company = create_company(user, name="  Planta Norte  ", description="  # Norte\n\nInfo  ")

    assert company.name == "Planta Norte"
    assert company.description == "# Norte\n\nInfo"
    assert company.owner == user
    membership = company.memberships.get()
    assert membership.user == user
    assert membership.role == CompanyMembership.Role.OWNER


@pytest.mark.django_db
def test_create_company_with_invalid_name_or_description_persists_nothing() -> None:
    user = make_user()

    for name in ("   ", "A" * 101):
        with pytest.raises(ValidationError):
            create_company(user, name=name)

    with pytest.raises(ValidationError):
        create_company(user, name="Planta", description="A" * 5001)

    assert not Company.objects.exists()
    assert not CompanyMembership.objects.exists()


@pytest.mark.django_db
def test_list_companies_returns_only_member_companies_sorted() -> None:
    user = make_user()
    other = make_user()
    second = create_company(user, name="beta")
    first = create_company(user, name="Alfa")
    duplicate = create_company(user, name="alfa")
    create_company(other, name="Ajena")

    items = list_companies(user)

    assert [item.company for item in items] == [first, duplicate, second]
    assert all(item.role == CompanyMembership.Role.OWNER for item in items)


@pytest.mark.django_db
def test_get_company_detail_lists_owner_first() -> None:
    owner = make_user()
    member = make_user()
    company = create_company(owner, name="Planta")
    CompanyMembership.objects.create(
        company=company, user=member, role=CompanyMembership.Role.MEMBER
    )

    detail = get_company_detail(owner, company.pk)

    assert detail is not None
    assert detail.company == company
    assert [m.user for m in detail.members] == [owner, member]


@pytest.mark.django_db
def test_get_company_detail_returns_none_for_non_member_or_missing() -> None:
    owner = make_user()
    stranger = make_user()
    company = create_company(owner, name="Planta")

    assert get_company_detail(stranger, company.pk) is None
    assert get_company_detail(owner, company.pk + 1000) is None


@pytest.mark.django_db
def test_is_member() -> None:
    owner = make_user()
    stranger = make_user()
    company = create_company(owner, name="Planta")

    assert is_member(owner, company.pk) is True
    assert is_member(stranger, company.pk) is False
    assert is_member(owner, company.pk + 1000) is False
