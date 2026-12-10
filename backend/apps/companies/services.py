from dataclasses import dataclass
from typing import Any

from django.db import transaction
from django.db.models.functions import Lower

from apps.companies.models import Company, CompanyMembership


@dataclass(frozen=True)
class CompanyListItem:
    company: Company
    role: str


@transaction.atomic
def create_company(user: Any, *, name: str) -> Company:
    company = Company.objects.create(name=name, owner=user)
    CompanyMembership.objects.create(company=company, user=user, role=CompanyMembership.Role.OWNER)
    return company


def list_companies(user: Any) -> list[CompanyListItem]:
    memberships = (
        CompanyMembership.objects.filter(user=user)
        .select_related("company")
        .order_by(Lower("company__name"), "company_id")
    )
    return [CompanyListItem(company=m.company, role=m.role) for m in memberships]


def is_member(user: Any, company_id: int) -> bool:
    return CompanyMembership.objects.filter(user=user, company_id=company_id).exists()
