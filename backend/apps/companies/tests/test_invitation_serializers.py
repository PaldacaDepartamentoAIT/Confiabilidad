import pytest

from apps.companies.api import messages
from apps.companies.api.serializers import validate_invitation_create_payload
from apps.emails import locales


@pytest.mark.parametrize("language", locales.SUPPORTED)
@pytest.mark.parametrize("code", ["already_member", "company_owner_required"])
def test_invitation_messages_and_neutral_confirmation_exist_in_all_languages(
    code: str, language: str
) -> None:
    assert messages.error_text(code, language).strip()
    assert messages.invitation_sent_text(language).strip()
    assert "12" in messages.rate_limited_text(language, seconds=12)


def test_validate_invitation_create_payload_normalizes_valid_email() -> None:
    result = validate_invitation_create_payload(
        {"email": "  Ana@Ejemplo.COM ", "language": "es"}, "es"
    )
    assert result == "ana@ejemplo.com"


@pytest.mark.parametrize(
    ("body", "field", "expected_code"),
    [
        ("no-dict", "non_field_errors", "invalid"),
        ({"email": "a@b.com", "extra": 1}, "extra", "unknown_field"),
        ({}, "email", "required"),
        ({"email": None}, "email", "null"),
        ({"email": 123}, "email", "invalid"),
        ({"email": "   "}, "email", "blank"),
        ({"email": f"{'a' * 250}@b.com"}, "email", "max_length"),
        ({"email": "ana@localhost"}, "email", "email_domain_without_dot"),
        ({"email": "ana@127.0.0.1"}, "email", "email_ip_domain"),
        ({"email": "no-es-correo"}, "email", "invalid"),
    ],
)
def test_validate_invitation_create_payload_rejects_invalid_inputs(
    body: object, field: str, expected_code: str
) -> None:
    errors = validate_invitation_create_payload(body, "es")
    assert isinstance(errors, dict)
    assert any(item["code"] == expected_code for item in errors[field])
