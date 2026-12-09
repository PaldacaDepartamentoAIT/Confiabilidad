from datetime import timedelta
from typing import Any

import pytest
from django.test import Client, override_settings
from django.utils import timezone

from apps.accounts import throttling
from apps.accounts.api import messages
from apps.accounts.models import PasswordResetRequest, User, UserSession
from apps.accounts.tests.factories import (
    DEFAULT_PASSWORD,
    StartedWithCode,
    make_pending,
    make_reset_request,
    make_user,
)

pytestmark = pytest.mark.django_db

STATUS = "/api/{client}/v1/password-reset/status"
VERIFY = "/api/{client}/v1/password-reset/verify"
RESEND = "/api/{client}/v1/password-reset/resend"
COMPLETE = "/api/{client}/v1/password-reset/complete"
GOOD_PASSWORD = "Kq7#mZ2!vR9p"


def _wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def _app(path: str, body: Any, **headers: str) -> Any:
    return Client().post(
        path.format(client="app"), body, content_type="application/json", headers=headers
    )


def _browser(client: Client, path: str, body: Any) -> Any:
    client.get("/api/browser/v1/auth/session")
    token = client.cookies["csrftoken"].value
    return client.post(
        path.format(client="browser"),
        body,
        content_type="application/json",
        headers={"X-CSRFToken": token},
    )


@pytest.fixture
def user() -> User:
    return make_user(email="ana@example.com", name="Ana García")


@pytest.fixture
def started(user: User) -> StartedWithCode:
    return make_reset_request(user.email)


def test_verify_reaccepts_validated_code_and_browser_requires_csrf(
    csrf_client: Client, started: StartedWithCode
) -> None:
    assert _app(VERIFY, {"public_id": started.public_id, "code": started.code}).json() == {
        "result": "verified"
    }
    assert (
        _browser(
            csrf_client, VERIFY, {"public_id": started.public_id, "code": started.code}
        ).status_code
        == 200
    )
    for path in (STATUS, VERIFY, RESEND, COMPLETE):
        assert (
            csrf_client.post(
                path.format(client="browser"),
                {"public_id": started.public_id, "code": started.code, "password": GOOD_PASSWORD},
                content_type="application/json",
            ).status_code
            == 403
        )


@pytest.mark.parametrize("language", ["es", "pt-BR", "en"])
def test_wrong_code_locks_after_five_attempts_and_returns_localized_errors(
    started: StartedWithCode, language: str
) -> None:
    wrong = _wrong(started.code)
    for _ in range(5):
        resp = _app(VERIFY, {"public_id": started.public_id, "code": wrong, "language": language})
        assert resp.status_code == 400
        assert resp.json() == {
            "code": "wrong_code",
            "message": messages.error_text("wrong_code", language),
        }
    locked = _app(
        VERIFY, {"public_id": started.public_id, "code": started.code, "language": language}
    )
    assert locked.status_code == 400
    assert locked.json() == {"code": "locked", "message": messages.error_text("locked", language)}


def test_resend_immediately_available_then_enforces_cooldown_and_cap(
    started: StartedWithCode,
) -> None:
    first_status = _app(STATUS, {"public_id": started.public_id}).json()
    assert first_status["resend_in"] == 0 and first_status["resends_left"] == 5

    resent = _app(RESEND, {"public_id": started.public_id})
    assert resent.status_code == 202 and resent.json() == {"result": "resent"}
    after = _app(STATUS, {"public_id": started.public_id}).json()
    assert after["resend_in"] > 0 and after["resends_left"] == 4

    cooldown_refused = _app(RESEND, {"public_id": started.public_id, "language": "en"})

    PasswordResetRequest.objects.update(
        last_sent_at=timezone.now() - timedelta(seconds=61), resend_count=5
    )
    cap_refused = _app(RESEND, {"public_id": started.public_id, "language": "en"})

    other = make_reset_request("ana@example.com")
    assert _app(VERIFY, {"public_id": other.public_id, "code": other.code}).status_code == 200
    validated_refused = _app(RESEND, {"public_id": other.public_id, "language": "en"})

    expected = {
        "code": "resend_unavailable",
        "message": messages.error_text("resend_unavailable", "en"),
    }
    for refused in (cooldown_refused, cap_refused, validated_refused):
        assert refused.status_code == 400
        assert refused.json() == expected


def test_complete_validates_code_preserves_on_policy_error_and_closes_all_sessions(
    user: User, started: StartedWithCode
) -> None:
    browser_session = Client()
    browser_session.get("/api/browser/v1/auth/session")
    assert (
        browser_session.post(
            "/api/browser/v1/auth/login",
            {"email": user.email, "password": DEFAULT_PASSWORD},
            content_type="application/json",
            headers={"X-CSRFToken": browser_session.cookies["csrftoken"].value},
        ).status_code
        == 200
    )
    app_login = Client().post(
        "/api/app/v1/auth/login",
        {"email": user.email, "password": DEFAULT_PASSWORD},
        content_type="application/json",
    )
    app_token = app_login.json()["session_token"]
    assert UserSession.objects.filter(user=user).count() == 2

    # Sin validar el código previamente, complete rechaza y suma un intento.
    unverified = _app(
        COMPLETE,
        {"public_id": started.public_id, "code": started.code, "password": GOOD_PASSWORD},
    )
    assert unverified.status_code == 400 and unverified.json()["code"] == "wrong_code"

    assert _app(VERIFY, {"public_id": started.public_id, "code": started.code}).status_code == 200
    weak = _app(
        COMPLETE,
        {
            "public_id": started.public_id,
            "code": started.code,
            "password": "short",
            "language": "pt-BR",
        },
    )
    assert weak.status_code == 400
    assert weak.json()["errors"]["password"][0]["code"] == "password_too_short"
    assert PasswordResetRequest.objects.get().failed_attempts == 1

    done = _app(
        COMPLETE,
        {"public_id": started.public_id, "code": started.code, "password": GOOD_PASSWORD},
    )
    assert done.status_code == 200 and done.json() == {"result": "password_reset"}
    assert not PasswordResetRequest.objects.exists()
    assert not UserSession.objects.filter(user=user).exists()
    assert browser_session.get("/api/browser/v1/auth/session").status_code == 401
    assert (
        Client().get("/api/app/v1/auth/session", headers={"X-Session-Token": app_token}).status_code
        == 401
    )
    assert _app(STATUS, {"public_id": started.public_id}).status_code == 404


@pytest.mark.parametrize("bad_id", ["unknown", "x" * 200, "a\x00b", "a\ud800b"])
def test_unknown_or_unstorable_public_id_returns_404(bad_id: str) -> None:
    for path in (STATUS, VERIFY, RESEND, COMPLETE):
        resp = _app(path, {"public_id": bad_id, "code": "123456", "password": GOOD_PASSWORD})
        assert resp.status_code == 404 and resp.json()["code"] == "not_found"


def test_registration_public_id_returns_404_in_password_reset_flow() -> None:
    pending = make_pending("reg@example.com")
    assert _app(STATUS, {"public_id": pending.public_id}).status_code == 404


@override_settings(PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR=2)
def test_flow_ip_limit_counts_verify_resend_complete_but_not_status(
    started: StartedWithCode,
) -> None:
    for _ in range(5):
        assert _app(STATUS, {"public_id": started.public_id}).status_code == 200
    assert _app(VERIFY, {"public_id": started.public_id, "code": "123456"}).status_code == 400
    assert _app(RESEND, {"public_id": started.public_id}).status_code == 202
    limited = _app(COMPLETE, {"public_id": started.public_id, "code": "123456", "password": "x"})
    assert limited.status_code == 429 and "Retry-After" in limited.headers
    # Independiente del límite de flujo de registro.
    assert throttling.check_flow_ip("127.0.0.1").allowed
