import pytest

from apps.companies.api import messages
from apps.companies.api.serializers import validate_invitation_token_payload
from apps.emails import locales


@pytest.mark.parametrize("language", locales.SUPPORTED)
@pytest.mark.parametrize("code", ["invitation_invalid", "invitation_email_mismatch"])
def test_invitation_resolution_messages_exist_in_all_languages(code: str, language: str) -> None:
    assert messages.error_text(code, language).strip()


def test_validate_invitation_token_payload_strips_valid_token() -> None:
    assert (
        validate_invitation_token_payload({"token": "  abc_123  ", "language": "en"}, "en")
        == "abc_123"
    )


@pytest.mark.parametrize(
    ("body", "field", "expected_code"),
    [
        ("bad", "non_field_errors", "invalid"),
        ({"token": "abc", "extra": 1}, "extra", "unknown_field"),
        ({}, "token", "required"),
        ({"token": None}, "token", "null"),
        ({"token": 123}, "token", "invalid"),
        ({"token": "   "}, "token", "blank"),
        ({"token": "a" * 257}, "token", "max_length"),
    ],
)
def test_validate_invitation_token_payload_rejects_invalid_inputs(
    body: object, field: str, expected_code: str
) -> None:
    errors = validate_invitation_token_payload(body, "es")
    assert isinstance(errors, dict)
    assert any(item["code"] == expected_code for item in errors[field])
