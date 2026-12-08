from typing import Any

import pytest
from django.test import Client, override_settings

from apps.accounts import password_reset, throttling
from apps.accounts.api import messages
from apps.accounts.models import PasswordResetRequest, PhantomProcess
from apps.accounts.tests.factories import make_user

pytestmark = pytest.mark.django_db

BROWSER = "/api/browser/v1/password-reset"
APP = "/api/app/v1/password-reset"


def _app_post(body: Any, ip: str = "192.0.2.1", **headers: str) -> Any:
    return Client(REMOTE_ADDR=ip).post(APP, body, content_type="application/json", headers=headers)


def _browser_post(client: Client, body: Any, **headers: str) -> Any:
    client.get("/api/browser/v1/auth/session")
    token = client.cookies["csrftoken"].value
    return client.post(
        BROWSER, body, content_type="application/json", headers={"X-CSRFToken": token, **headers}
    )


def _assert_limited(response: Any, language: str = "es") -> None:
    assert response.status_code == 429
    body = response.json()
    assert set(body) == {"message", "retry_after"}
    assert body["retry_after"] > 0
    assert response.headers["Retry-After"] == str(body["retry_after"])
    assert body["message"] == messages.rate_limited_text(language, seconds=body["retry_after"])


def test_active_account_from_app_returns_neutral_202_and_queues_slot() -> None:
    make_user(email="ana@example.com")

    response = _app_post({"email": " Ana@Example.com ", "language": "pt-BR"})

    assert response.status_code == 202
    slot = PhantomProcess.objects.get(purpose=PhantomProcess.Purpose.PASSWORD_RESET)
    assert response.json() == {
        "public_id": slot.public_id,
        "message": messages.password_reset_neutral_text("pt-BR"),
    }
    assert slot.email == "ana@example.com"
    assert slot.payload == {"language": "pt-BR"}
    assert not PasswordResetRequest.objects.exists()


def test_unknown_email_returns_same_neutral_202_and_creates_no_reset_request() -> None:
    response = _app_post({"email": "missing@example.com", "language": "en"})

    assert response.status_code == 202
    slot = PhantomProcess.objects.get(purpose=PhantomProcess.Purpose.PASSWORD_RESET)
    assert response.json() == {
        "public_id": slot.public_id,
        "message": messages.password_reset_neutral_text("en"),
    }
    password_reset.resolve_password_reset(slot.public_id)
    assert not PasswordResetRequest.objects.exists()
    assert PhantomProcess.objects.filter(public_id=slot.public_id, payload__isnull=True).exists()


def test_inactive_account_returns_same_neutral_202_and_creates_no_reset_request() -> None:
    make_user(email="disabled@example.com", is_active=False)

    response = _app_post({"email": "disabled@example.com"})

    assert response.status_code == 202
    slot = PhantomProcess.objects.get(purpose=PhantomProcess.Purpose.PASSWORD_RESET)
    assert response.json() == {
        "public_id": slot.public_id,
        "message": messages.password_reset_neutral_text("es"),
    }
    password_reset.resolve_password_reset(slot.public_id)
    assert not PasswordResetRequest.objects.exists()


def test_browser_with_csrf_succeeds_and_without_csrf_is_rejected(csrf_client: Client) -> None:
    rejected = csrf_client.post(
        BROWSER, {"email": "ana@example.com"}, content_type="application/json"
    )
    assert rejected.status_code == 403
    assert not PhantomProcess.objects.exists()

    accepted = _browser_post(csrf_client, {"email": "ana@example.com"})
    assert accepted.status_code == 202
    assert PhantomProcess.objects.count() == 1


@override_settings(PASSWORD_RESET_RATE_IP_PER_HOUR=1)
def test_browser_rejected_for_csrf_does_not_spend_ip_quota() -> None:
    browser = Client(enforce_csrf_checks=True, REMOTE_ADDR="192.0.2.1")
    assert (
        browser.post(
            BROWSER, {"email": "a@example.com"}, content_type="application/json"
        ).status_code
        == 403
    )
    assert _app_post({"email": "a@example.com"}).status_code == 202


def test_app_needs_no_csrf() -> None:
    response = Client(enforce_csrf_checks=True).post(
        APP, {"email": "ana@example.com"}, content_type="application/json"
    )

    assert response.status_code == 202


@pytest.mark.parametrize(
    ("payload", "expected_code"),
    [
        ({}, "required"),
        ({"email": ""}, "blank"),
        ({"email": "not-an-email"}, "invalid"),
        ({"email": "a\ud800@example.com"}, "surrogate_characters_not_allowed"),
    ],
)
def test_invalid_email_returns_400_with_localized_field_error(
    payload: dict[str, Any], expected_code: str
) -> None:
    response = _app_post(payload, **{"Accept-Language": "en-US"})

    assert response.status_code == 400
    expected = {
        "code": expected_code,
        "message": messages.error_text(expected_code, "en", field="email"),
    }
    errors = response.json()["errors"]["email"]
    if expected_code == "surrogate_characters_not_allowed":
        assert expected in errors
    else:
        assert errors == [expected]
    assert not PhantomProcess.objects.exists()


def test_unreadable_body_returns_400_and_counts_toward_ip_limit() -> None:
    with override_settings(PASSWORD_RESET_RATE_IP_PER_HOUR=1):
        bad = Client(REMOTE_ADDR="192.0.2.1").post(
            APP, "{broken", content_type="application/json", headers={"Accept-Language": "es"}
        )
        assert bad.status_code == 400
        _assert_limited(_app_post({"email": "ana@example.com"}), language="es")


@override_settings(PASSWORD_RESET_RATE_IP_PER_HOUR=2)
def test_ip_limit_rejects_before_validating_and_isolated_by_ip() -> None:
    assert _app_post({"email": "a@example.com"}).status_code == 202
    assert _app_post({"email": "bad"}).status_code == 400

    _assert_limited(_app_post({"email": "b@example.com"}))
    _assert_limited(_app_post(["not", "a", "dict"]))
    assert PhantomProcess.objects.count() == 1
    assert _app_post({"email": "b@example.com"}, ip="198.51.100.7").status_code == 202


@override_settings(PASSWORD_RESET_RATE_IP_PER_HOUR=2)
def test_email_ip_limit_applies_after_validation_and_does_not_spend_ip_quota() -> None:
    assert _app_post({"email": "Ana@Example.com"}).status_code == 202

    _assert_limited(
        _app_post({"email": "ana@example.com"}, **{"Accept-Language": "en"}), language="en"
    )
    assert _app_post({"email": "other@example.com"}).status_code == 202


def test_registration_rate_limits_do_not_block_password_reset_endpoint() -> None:
    for second in range(20):
        throttling.check_ip("192.0.2.1", now=1_000_000.0 + second)

    assert _app_post({"email": "ana@example.com"}).status_code == 202
