from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError

from apps.accounts.api.serializers import _forbidden_characters
from apps.accounts.validators import canonical_registration_email, validate_registration_email
from apps.companies.api import messages
from apps.companies.models import DESCRIPTION_MAX_LENGTH
from apps.companies.services import CompanyDetail, CompanyListItem

_ALLOWED_BODY_KEYS = frozenset({"name", "description", "language"})
_ALLOWED_INVITATION_KEYS = frozenset({"email", "language"})
_COMPANY_NAME_MAX = 100
_EMAIL_MAX = 254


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
    errors.setdefault(key, []).append(_error(code, language, field=key))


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


def validate_invitation_create_payload(
    body: Any, language: str
) -> str | dict[str, list[dict[str, str]]]:
    errors: dict[str, list[dict[str, str]]] = {}
    if not isinstance(body, dict):
        _add_error(errors, "non_field_errors", "invalid", language)
        return errors

    for key in body:
        if key not in _ALLOWED_INVITATION_KEYS:
            _add_error(errors, str(key), "unknown_field", language)

    email_value: str | None = None
    if "email" not in body:
        _add_error(errors, "email", "required", language)
    elif body["email"] is None:
        _add_error(errors, "email", "null", language)
    elif not isinstance(body["email"], str):
        _add_error(errors, "email", "invalid", language)
    elif (forbidden := _forbidden_characters(body["email"])) is not None:
        _add_error(errors, "email", str(forbidden.code), language)
    else:
        cleaned = body["email"].strip()
        if not cleaned:
            _add_error(errors, "email", "blank", language)
        elif len(cleaned) > _EMAIL_MAX:
            _add_error(errors, "email", "max_length", language)
        else:
            canonical = canonical_registration_email(cleaned.lower())
            try:
                validate_registration_email(canonical)
            except DjangoValidationError as exc:
                for item in exc.error_list:
                    _add_error(errors, "email", str(item.code or "invalid"), language)
            else:
                email_value = canonical

    if errors or email_value is None:
        return errors
    return email_value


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
