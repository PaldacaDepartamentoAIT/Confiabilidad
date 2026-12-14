from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.api.serializers import _forbidden_characters
from apps.companies.api import messages
from apps.companies.models import CompanyProperty
from apps.companies.services import (
    CompanyDetail,
    CompanyListItem,
    PropertyInput,
    validate_property_value,
)

_ALLOWED_BODY_KEYS = frozenset({"name", "properties", "language"})
_ALLOWED_PROPERTY_KEYS = frozenset({"name", "type", "value"})
_COMPANY_NAME_MAX = 100
_PROPERTY_VALUE_MAX = 500


def _error(code: str, language: str, *, field: str = "") -> dict[str, str]:
    params: dict[str, object] | None = None
    if code == "name_too_long":
        params = {"max": _COMPANY_NAME_MAX}
    elif code == "value_too_long":
        params = {"max": _PROPERTY_VALUE_MAX}
    return {
        "code": code,
        "message": messages.error_text(code, language, field=field, params=params),
    }


def _add_error(
    errors: dict[str, list[dict[str, str]]],
    key: str,
    code: str,
    language: str,
    *,
    field: str = "",
) -> None:
    errors.setdefault(key, []).append(_error(code, language, field=field))


def _validate_text_field(
    data: dict[str, Any],
    key: str,
    *,
    error_key: str,
    max_length: int,
    too_long_code: str,
    errors: dict[str, list[dict[str, str]]],
    language: str,
) -> str | None:
    if key not in data:
        _add_error(errors, error_key, "required", language)
        return None
    raw = data[key]
    if raw is None:
        _add_error(errors, error_key, "null", language)
        return None
    if not isinstance(raw, str):
        _add_error(errors, error_key, "invalid", language)
        return None
    forbidden = _forbidden_characters(raw)
    if forbidden is not None:
        _add_error(errors, error_key, str(forbidden.code), language)
        return None
    cleaned = raw.strip()
    if not cleaned:
        _add_error(errors, error_key, "blank", language)
        return None
    if len(cleaned) > max_length:
        _add_error(errors, error_key, too_long_code, language)
        return None
    return cleaned


def _validate_property_item(
    item: Any,
    index: int,
    seen_names: set[str],
    errors: dict[str, list[dict[str, str]]],
    language: str,
) -> PropertyInput | None:
    prefix = f"properties.{index}"
    if not isinstance(item, dict):
        _add_error(errors, prefix, "invalid", language)
        return None

    for extra_key in item:
        if extra_key not in _ALLOWED_PROPERTY_KEYS:
            _add_error(errors, f"{prefix}.{extra_key}", "unknown_field", language)

    prop_name = _validate_text_field(
        item,
        "name",
        error_key=f"{prefix}.name",
        max_length=_COMPANY_NAME_MAX,
        too_long_code="max_length",
        errors=errors,
        language=language,
    )
    if prop_name is not None:
        if prop_name in seen_names:
            _add_error(errors, f"{prefix}.name", "duplicate_property_name", language)
            prop_name = None
        else:
            seen_names.add(prop_name)

    prop_type = _validate_text_field(
        item,
        "type",
        error_key=f"{prefix}.type",
        max_length=10,
        too_long_code="unknown_property_type",
        errors=errors,
        language=language,
    )
    if prop_type is not None and prop_type not in CompanyProperty.Type.values:
        _add_error(errors, f"{prefix}.type", "unknown_property_type", language)
        prop_type = None

    validated_value: Any = None
    value_valid = False
    if "value" not in item:
        _add_error(errors, f"{prefix}.value", "required", language)
    elif item["value"] is None:
        _add_error(errors, f"{prefix}.value", "null", language)
    else:
        raw_value = item["value"]
        if isinstance(raw_value, str) and (forbidden := _forbidden_characters(raw_value)):
            _add_error(errors, f"{prefix}.value", str(forbidden.code), language)
        elif prop_type is not None:
            try:
                validated_value = validate_property_value(prop_type, raw_value)
                value_valid = True
            except DjangoValidationError as error:
                code = error.code or "invalid"
                if code == "required":
                    code = "blank"
                _add_error(errors, f"{prefix}.value", code, language)

    if prop_name is None or prop_type is None or not value_valid:
        return None
    return PropertyInput(name=prop_name, type=prop_type, value=validated_value)


def validate_company_create_payload(
    body: Any, language: str
) -> tuple[str, list[PropertyInput]] | dict[str, list[dict[str, str]]]:
    errors: dict[str, list[dict[str, str]]] = {}
    if not isinstance(body, dict):
        _add_error(errors, "non_field_errors", "invalid", language)
        return errors

    for key in body:
        if key not in _ALLOWED_BODY_KEYS:
            _add_error(errors, str(key), "unknown_field", language)

    name = _validate_text_field(
        body,
        "name",
        error_key="name",
        max_length=_COMPANY_NAME_MAX,
        too_long_code="name_too_long",
        errors=errors,
        language=language,
    )

    properties: list[PropertyInput] = []
    if "properties" in body:
        raw_props = body["properties"]
        if raw_props is None:
            _add_error(errors, "properties", "null", language)
        elif not isinstance(raw_props, list):
            _add_error(errors, "properties", "invalid", language)
        else:
            seen_names: set[str] = set()
            for index, item in enumerate(raw_props):
                parsed = _validate_property_item(item, index, seen_names, errors, language)
                if parsed is not None:
                    properties.append(parsed)

    if errors or name is None:
        return errors
    return (name, properties)


def serialize_company_summary(item: CompanyListItem) -> dict[str, Any]:
    return {
        "id": item.company.pk,
        "name": item.company.name,
        "role": item.role,
    }


def serialize_company_detail(detail: CompanyDetail) -> dict[str, Any]:
    return {
        "id": detail.company.pk,
        "name": detail.company.name,
        "properties": [
            {
                "id": prop.pk,
                "name": prop.name,
                "type": prop.type,
                "value": prop.value,
            }
            for prop in detail.properties
        ],
        "members": [
            {
                "name": member.user.name,
                "email": member.user.email,
                "role": member.role,
            }
            for member in detail.members
        ],
    }


class CompanySerializerPlaceholder(serializers.Serializer[dict[str, Any]]):
    pass
