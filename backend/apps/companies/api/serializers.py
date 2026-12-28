from typing import Any

from apps.accounts.api.serializers import _forbidden_characters
from apps.companies.api import messages
from apps.companies.models import DESCRIPTION_MAX_LENGTH
from apps.companies.services import CompanyDetail, CompanyListItem

_ALLOWED_BODY_KEYS = frozenset({"name", "description", "language"})
_COMPANY_NAME_MAX = 100


def _error(code: str, language: str, *, field: str = "") -> dict[str, str]:
    params: dict[str, object] | None = None
    if code == "name_too_long":
        params = {"max": _COMPANY_NAME_MAX}
    elif code == "description_too_long":
        params = {"max": DESCRIPTION_MAX_LENGTH}
    return {
        "code": code,
        "message": messages.error_text(code, language, field=field, params=params),
    }


def _add_error(
    errors: dict[str, list[dict[str, str]]],
    key: str,
    code: str,
    language: str,
) -> None:
    errors.setdefault(key, []).append(_error(code, language))


def validate_company_create_payload(
    body: Any, language: str
) -> tuple[str, str] | dict[str, list[dict[str, str]]]:
    errors: dict[str, list[dict[str, str]]] = {}
    if not isinstance(body, dict):
        _add_error(errors, "non_field_errors", "invalid", language)
        return errors

    for key in body:
        if key not in _ALLOWED_BODY_KEYS:
            _add_error(errors, str(key), "unknown_field", language)

    name: str | None = None
    if "name" not in body:
        _add_error(errors, "name", "required", language)
    elif body["name"] is None:
        _add_error(errors, "name", "null", language)
    elif not isinstance(body["name"], str):
        _add_error(errors, "name", "invalid", language)
    elif (forbidden := _forbidden_characters(body["name"])) is not None:
        _add_error(errors, "name", str(forbidden.code), language)
    else:
        cleaned = body["name"].strip()
        if not cleaned:
            _add_error(errors, "name", "blank", language)
        elif len(cleaned) > _COMPANY_NAME_MAX:
            _add_error(errors, "name", "name_too_long", language)
        else:
            name = cleaned

    description = ""
    if "description" in body:
        raw_desc = body["description"]
        if raw_desc is None:
            _add_error(errors, "description", "null", language)
        elif not isinstance(raw_desc, str):
            _add_error(errors, "description", "invalid", language)
        elif (forbidden := _forbidden_characters(raw_desc)) is not None:
            _add_error(errors, "description", str(forbidden.code), language)
        else:
            cleaned_desc = raw_desc.strip()
            if len(cleaned_desc) > DESCRIPTION_MAX_LENGTH:
                _add_error(errors, "description", "description_too_long", language)
            else:
                description = cleaned_desc

    if errors or name is None:
        return errors
    return (name, description)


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
        "description": detail.company.description,
        "members": [
            {
                "name": member.user.name,
                "email": member.user.email,
                "role": member.role,
            }
            for member in detail.members
        ],
    }
