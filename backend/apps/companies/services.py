import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db import transaction
from django.db.models import Case, IntegerField, Value, When
from django.db.models.functions import Lower
from django.utils.translation import gettext_lazy as _

from apps.companies.models import Company, CompanyMembership, CompanyProperty

_INT32_MIN = -(2**31)
_INT32_MAX = 2**31 - 1
_TEXT_MAX_LENGTH = 500
_URL_VALIDATOR = URLValidator(schemes=["http", "https"])


@dataclass(frozen=True)
class PropertyInput:
    name: str
    type: str
    value: Any


@dataclass(frozen=True)
class CompanyListItem:
    company: Company
    role: str


@dataclass(frozen=True)
class CompanyDetail:
    company: Company
    members: Sequence[CompanyMembership]
    properties: Sequence[CompanyProperty]


class PropertyValidationError(ValidationError):
    def __init__(
        self,
        message: Any,
        *,
        code: str,
        index: int | None = None,
        field: str = "value",
    ) -> None:
        super().__init__(message, code=code)
        self.index = index
        self.field = field


def _validate_non_empty_text(value: Any, *, max_length: int | None = None) -> str:
    if not isinstance(value, str):
        raise ValidationError(_("Value must be text."), code="invalid")
    cleaned = value.strip()
    if not cleaned:
        raise ValidationError(_("This field may not be blank."), code="required")
    if max_length is not None and len(cleaned) > max_length:
        raise ValidationError(
            _("Ensure this value has at most %(max)d characters.") % {"max": max_length},
            code="value_too_long",
        )
    return cleaned


def validate_property_value(prop_type: str, value: Any) -> Any:
    if prop_type not in CompanyProperty.Type.values:
        raise ValidationError(_("Unknown property type."), code="unknown_property_type")

    if prop_type == CompanyProperty.Type.STRING:
        return _validate_non_empty_text(value, max_length=_TEXT_MAX_LENGTH)

    if prop_type == CompanyProperty.Type.INT:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError(_("Enter a valid integer."), code="invalid_int")
        if value < _INT32_MIN or value > _INT32_MAX:
            raise ValidationError(
                _("Integer must be between -2147483648 and 2147483647."),
                code="int_out_of_range",
            )
        return value

    if prop_type == CompanyProperty.Type.FLOAT:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError(_("Enter a valid decimal number."), code="invalid_float")
        number = float(value)
        if not math.isfinite(number):
            raise ValidationError(_("Decimal value must be finite."), code="invalid_float")
        return number

    if prop_type == CompanyProperty.Type.EMAIL:
        cleaned = _validate_non_empty_text(value, max_length=_TEXT_MAX_LENGTH)
        try:
            validate_email(cleaned)
        except ValidationError as error:
            raise ValidationError(
                _("Enter a valid email address."), code="invalid_email"
            ) from error
        return cleaned

    cleaned = _validate_non_empty_text(value)
    parts = urlsplit(cleaned)
    if parts.scheme and parts.scheme.lower() not in {"http", "https"}:
        raise ValidationError(
            _("URL scheme must be http or https."),
            code="url_scheme_not_allowed",
        )
    try:
        _URL_VALIDATOR(cleaned)
    except ValidationError as error:
        raise ValidationError(_("Enter a valid URL."), code="invalid_url") from error
    return cleaned


@transaction.atomic
def create_company(user: Any, *, name: str, properties: Sequence[PropertyInput] = ()) -> Company:
    company = Company.objects.create(name=name, owner=user)
    CompanyMembership.objects.create(company=company, user=user, role=CompanyMembership.Role.OWNER)

    seen_names: set[str] = set()
    for index, prop in enumerate(properties):
        prop_name = prop.name.strip()
        if not prop_name:
            raise PropertyValidationError(
                _("Property name may not be blank."),
                code="required",
                index=index,
                field="name",
            )
        if len(prop_name) > 100:
            raise PropertyValidationError(
                _("Ensure property name has at most 100 characters."),
                code="max_length",
                index=index,
                field="name",
            )
        if prop_name in seen_names:
            raise PropertyValidationError(
                _("Duplicate property name."),
                code="duplicate_property_name",
                index=index,
                field="name",
            )
        seen_names.add(prop_name)

        try:
            cleaned_value = validate_property_value(prop.type, prop.value)
        except ValidationError as error:
            code = error.code or "invalid"
            field = "type" if code == "unknown_property_type" else "value"
            raise PropertyValidationError(
                error.messages[0],
                code=code,
                index=index,
                field=field,
            ) from error

        CompanyProperty.objects.create(
            company=company,
            name=prop_name,
            type=prop.type,
            value=cleaned_value,
        )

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
    properties = list(company.properties.order_by("id"))
    return CompanyDetail(company=company, members=members, properties=properties)


def is_member(user: Any, company_id: int) -> bool:
    return CompanyMembership.objects.filter(user=user, company_id=company_id).exists()
