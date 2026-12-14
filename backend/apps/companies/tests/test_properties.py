import math

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.accounts.tests.factories import make_user
from apps.companies.models import Company, CompanyMembership, CompanyProperty
from apps.companies.services import (
    PropertyInput,
    PropertyValidationError,
    create_company,
    get_company_detail,
    validate_property_value,
)


@pytest.mark.parametrize(
    ("prop_type", "value", "expected"),
    [
        ("string", "  Valencia  ", "Valencia"),
        ("string", "A" * 500, "A" * 500),
        ("int", 0, 0),
        ("int", -2_147_483_648, -2_147_483_648),
        ("int", 2_147_483_647, 2_147_483_647),
        ("float", 0, 0.0),
        ("float", -12.75, -12.75),
        ("email", "  info@example.com  ", "info@example.com"),
        ("link", "https://example.com/planta?a=1", "https://example.com/planta?a=1"),
        ("link", "http://localhost:8000/status", "http://localhost:8000/status"),
    ],
)
def test_validate_property_value_accepts_valid_inputs(
    prop_type: str, value: object, expected: object
) -> None:
    assert validate_property_value(prop_type, value) == expected


@pytest.mark.parametrize(
    ("prop_type", "value", "expected_code"),
    [
        ("unknown", "x", "unknown_property_type"),
        ("string", "", "required"),
        ("string", "   ", "required"),
        ("string", 123, "invalid"),
        ("string", "A" * 501, "value_too_long"),
        ("int", True, "invalid_int"),
        ("int", False, "invalid_int"),
        ("int", 1.5, "invalid_int"),
        ("int", "42", "invalid_int"),
        ("int", -2_147_483_649, "int_out_of_range"),
        ("int", 2_147_483_648, "int_out_of_range"),
        ("float", True, "invalid_float"),
        ("float", "3.14", "invalid_float"),
        ("float", math.nan, "invalid_float"),
        ("float", math.inf, "invalid_float"),
        ("float", -math.inf, "invalid_float"),
        ("email", "", "required"),
        ("email", "no-es-correo", "invalid_email"),
        ("email", f"{'a' * 490}@example.com", "value_too_long"),
        ("link", "", "required"),
        ("link", "/relativa", "invalid_url"),
        ("link", "example.com", "invalid_url"),
        ("link", "http://", "invalid_url"),
        ("link", "javascript:alert(1)", "url_scheme_not_allowed"),
        ("link", "ftp://example.com/file", "url_scheme_not_allowed"),
    ],
)
def test_validate_property_value_rejects_invalid_inputs(
    prop_type: str, value: object, expected_code: str
) -> None:
    with pytest.raises(ValidationError) as exc_info:
        validate_property_value(prop_type, value)
    assert exc_info.value.code == expected_code


@pytest.mark.django_db
def test_create_company_with_properties_and_detail_order() -> None:
    user = make_user()
    company = create_company(
        user,
        name="Planta Sur",
        properties=[
            PropertyInput(name="ubicacion", type="string", value="Valencia"),
            PropertyInput(name="empleados", type="int", value=25),
            PropertyInput(name="capacidad", type="float", value=98.5),
            PropertyInput(name="contacto", type="email", value="planta@example.com"),
            PropertyInput(name="web", type="link", value="https://planta.example.com"),
        ],
    )

    detail = get_company_detail(user, company.pk)
    assert detail is not None
    assert [(p.name, p.type, p.value) for p in detail.properties] == [
        ("ubicacion", "string", "Valencia"),
        ("empleados", "int", 25),
        ("capacidad", "float", 98.5),
        ("contacto", "email", "planta@example.com"),
        ("web", "link", "https://planta.example.com"),
    ]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("properties", "expected_code", "expected_field"),
    [
        ([PropertyInput(name="   ", type="string", value="ok")], "required", "name"),
        ([PropertyInput(name="A" * 101, type="string", value="ok")], "max_length", "name"),
        (
            [
                PropertyInput(name="ciudad", type="string", value="Valencia"),
                PropertyInput(name="ciudad", type="string", value="Caracas"),
            ],
            "duplicate_property_name",
            "name",
        ),
        (
            [
                PropertyInput(name="ciudad", type="string", value="Valencia"),
                PropertyInput(name="web", type="link", value="javascript:alert(1)"),
            ],
            "url_scheme_not_allowed",
            "value",
        ),
    ],
)
def test_create_company_with_invalid_property_persists_nothing(
    properties: list[PropertyInput], expected_code: str, expected_field: str
) -> None:
    user = make_user()

    with pytest.raises(PropertyValidationError) as exc_info:
        create_company(user, name="Planta Fallida", properties=properties)

    assert exc_info.value.code == expected_code
    assert exc_info.value.field == expected_field
    assert not Company.objects.exists()
    assert not CompanyMembership.objects.exists()
    assert not CompanyProperty.objects.exists()


@pytest.mark.django_db
def test_company_property_unique_constraint_and_cascade() -> None:
    user = make_user()
    company = create_company(
        user, name="Planta", properties=[PropertyInput(name="ciudad", type="string", value="A")]
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyProperty.objects.bulk_create(
            [CompanyProperty(company=company, name="ciudad", type="string", value="B")]
        )

    company.delete()
    assert not CompanyProperty.objects.exists()
