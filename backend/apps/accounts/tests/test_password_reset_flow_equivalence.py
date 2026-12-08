from collections.abc import Callable
from datetime import timedelta
from typing import Any
from unittest import mock

import pytest
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from apps.accounts import conf, password_reset
from apps.accounts.models import PasswordResetRequest, PhantomProcess
from apps.accounts.tests.factories import make_reset_request, make_user

pytestmark = pytest.mark.django_db

WRONG = "000000"
PASSWORD = "Kq7#mZ2!vR9p"
Step = tuple[int, Any, dict[str, str], dict[str, Any], int]


def _real(email: str = "ana@x.com") -> str:
    make_user(email=email)
    started = make_reset_request(email)
    assert started.code != WRONG
    return started.public_id


def _phantom_missing(email: str = "missing@x.com") -> str:
    started = password_reset.start(email=email)
    password_reset.resolve_password_reset(started.public_id)
    return started.public_id


def _phantom_inactive(email: str = "inactive@x.com") -> str:
    make_user(email=email, is_active=False)
    started = password_reset.start(email=email)
    password_reset.resolve_password_reset(started.public_id)
    return started.public_id


def _process(public_id: str) -> Any:
    return PasswordResetRequest.objects.filter(
        public_id=public_id
    ) or PhantomProcess.objects.filter(
        public_id=public_id, purpose=PhantomProcess.Purpose.PASSWORD_RESET
    )


def _pin(public_id: str, **changes: Any) -> None:
    _process(public_id).update(**changes)


def _browser() -> Client:
    client = Client(enforce_csrf_checks=True)
    client.get("/api/browser/v1/auth/session")
    return client


def _post(action: str, body: dict[str, str], browser: Client | None = None) -> Step:
    client, route = Client(), "app"
    sent: dict[str, str] = {}
    if browser is not None:
        client, route = browser, "browser"
        sent = {"X-CSRFToken": browser.cookies["csrftoken"].value}
    with CaptureQueriesContext(connection) as queries:
        response = client.post(
            f"/api/{route}/v1/password-reset/{action}",
            body,
            content_type="application/json",
            headers=sent,
        )
    headers = {name: value for name, value in response.headers.items()}
    cookies = {name: (morsel.value, dict(morsel)) for name, morsel in response.cookies.items()}
    return response.status_code, response.json(), headers, cookies, len(queries.captured_queries)


def _journey(public_id: str) -> list[Step]:
    now = timezone.now()
    ident = {"public_id": public_id}
    wrong = {**ident, "code": WRONG}
    browser = _browser()
    steps: list[Step] = []
    # Estado inicial: resend_in == 0, reenvío inmediato habilitado y 5 reenvíos disponibles.
    _pin(public_id, code_expires_at=now + timedelta(minutes=10), last_sent_at=None)
    steps.append(_post("status", ident, browser))
    steps.append(_post("complete", {**wrong, "password": PASSWORD}))
    for _ in range(4):
        steps.append(_post("verify", wrong, browser))
    steps.append(_post("verify", wrong))
    _pin(public_id, code_expires_at=now + timedelta(minutes=10), last_sent_at=None)
    steps.append(_post("status", ident))
    steps.append(_post("complete", {**wrong, "password": PASSWORD}))
    with mock.patch.object(timezone, "now", return_value=timezone.now()):
        steps.append(_post("resend", ident))
        steps.append(_post("status", ident))
    _pin(public_id, code_expires_at=now + timedelta(minutes=10), last_sent_at=now)
    steps.append(_post("resend", ident))
    steps.append(_post("verify", wrong))
    _pin(public_id, resend_count=5, last_sent_at=now - timedelta(minutes=2))
    steps.append(_post("resend", ident))
    _pin(public_id, code_expires_at=now - timedelta(minutes=1))
    steps.append(_post("verify", wrong))
    _pin(public_id, code_expires_at=now - timedelta(minutes=20))
    steps.append(_post("status", ident))
    steps.append(_post("verify", wrong))
    steps.append(_post("resend", ident))
    steps.append(_post("complete", {**wrong, "password": PASSWORD}))
    return steps


def test_real_missing_and_inactive_match_exactly_through_the_whole_flow() -> None:
    real = _journey(_real())
    missing = _journey(_phantom_missing())
    inactive = _journey(_phantom_inactive())

    assert real == missing == inactive
    assert real[7][1]["locked"] is True
    assert real[10][1]["code_expires_in"] == conf.code_ttl().total_seconds()
    codes = [step[1].get("code", step[0]) for step in real]
    assert codes == [
        200,
        *["wrong_code"] * 5,
        "locked",
        200,
        "locked",
        202,
        200,
        "resend_unavailable",
        "wrong_code",
        "resend_unavailable",
        "code_expired",
        200,
        "expired",
        "expired",
        "expired",
    ]


@pytest.mark.parametrize(
    ("source", "email"),
    [
        (_real, "ana@x.com"),
        (_phantom_missing, "missing@x.com"),
        (_phantom_inactive, "inactive@x.com"),
    ],
    ids=["real", "missing", "inactive"],
)
def test_repeated_request_turns_old_identifier_into_not_found(
    source: Callable[[str], str], email: str
) -> None:
    old = source(email)
    repeated = password_reset.start(email=email)
    assert _post("status", {"public_id": old})[0] == 200

    password_reset.resolve_password_reset(repeated.public_id)

    assert _post("status", {"public_id": old})[0] == 404
    assert _post("status", {"public_id": repeated.public_id})[0] == 200
