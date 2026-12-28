from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from apps.companies.models import DESCRIPTION_MAX_LENGTH, Company, CompanyMembership


@dataclass(frozen=True)
class CompanyListItem:
    company: Company
    role: str


@dataclass(frozen=True)
class CompanyDetail:
    company: Company
    members: Sequence[CompanyMembership]


def validate_description(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError(_("Description must be text."), code="invalid")
    cleaned = value.strip()
    if len(cleaned) > DESCRIPTION_MAX_LENGTH:
        raise ValidationError(
            _("Ensure description has at most %(max)d characters.")
            % {"max": DESCRIPTION_MAX_LENGTH},
            code="description_too_long",
        )
    return cleaned


@transaction.atomic
def create_company(user: Any, *, name: str, description: str = "") -> Company:
    cleaned_description = validate_description(description)
    company = Company.objects.create(name=name, description=cleaned_description, owner=user)
    CompanyMembership.objects.create(company=company, user=user, role=CompanyMembership.Role.OWNER)
    return company


def list_companies(user: Any) -> list[CompanyListItem]:
    memberships = (
        CompanyMembership.objects.filter(user=user)
        .select_related("company")
        .order_by(Lower("company__name"), "company_id")
    )
    return [CompanyListItem(company=m.company, role=m.role) for m in memberships]


def get_company_detail(user: Any, company_id: int) -> CompanyDetail | None:
    if not is_member(user, company_id):
        return None
    company = Company.objects.get(pk=company_id)
    members = list(
        company.memberships.select_related("user")
        .annotate(
            is_owner=Case(
                When(role=CompanyMembership.Role.OWNER, then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            )
        )
        .order_by("is_owner", "created_at", "id")
    )
    return CompanyDetail(company=company, members=members)


def is_member(user: Any, company_id: int) -> bool:
    return CompanyMembership.objects.filter(user=user, company_id=company_id).exists()
