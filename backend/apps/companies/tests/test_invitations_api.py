import json
import secrets
from typing import Any

import pytest
from django.core.cache import cache
from django.test import Client

from apps.accounts.models import User
from apps.accounts.tests.factories import DEFAULT_PASSWORD, make_user
from apps.companies.models import CompanyInvitation, CompanyMembership
from apps.companies.services import create_company
from apps.consents.models import UserTerms
from apps.consents.tests.factories import publish_version


def _client(ip: str | None = None) -> Client:
    addr = ip or f"10.{secrets.randbelow(254) + 1}.{secrets.randbelow(254) + 1}.1"
    return Client(enforce_csrf_checks=True, REMOTE_ADDR=addr)


def _login_headers(
    client: Client, kind: str, user: User, *, accept_terms: bool = True
) -> dict[str, str]:
    if accept_terms:
        UserTerms.objects.create(user=user, terms=publish_version()["es"])
    if kind == "browser":
        client.get("/api/browser/v1/auth/session")
    headers = {"X-CSRFToken": client.cookies["csrftoken"].value} if kind == "browser" else {}
    resp = client.post(
        f"/api/{kind}/v1/auth/login",
        data=json.dumps({"email": user.email, "password": DEFAULT_PASSWORD, "language": "es"}),
        content_type="application/json",
        headers=headers,
    )
    assert resp.status_code == 200
    if kind == "app":
        return {"X-Session-Token": resp.json()["session_token"]}
    return {"X-CSRFToken": client.cookies["csrftoken"].value}


def _post(
    client: Client, kind: str, company_id: int, payload: dict[str, Any], headers: dict[str, str]
) -> Any:
    return client.post(
        f"/api/{kind}/v1/companies/{company_id}/invitations",
        data=json.dumps(payload),
        content_type="application/json",
        headers=headers,
    )


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_invite_requires_auth_terms_csrf_and_owner_role(kind: str) -> None:
    owner = make_user(email="owner@example.com")
    member = make_user(email="member@example.com")
    outsider = make_user(email="outsider@example.com")
    company = create_company(owner, name="Planta Norte")
    CompanyMembership.objects.create(
        company=company, user=member, role=CompanyMembership.Role.MEMBER
    )

    anon = _client()
    if kind == "browser":
        anon.get("/api/browser/v1/auth/session")
        csrf = {"X-CSRFToken": anon.cookies["csrftoken"].value}
        assert _post(anon, "browser", company.pk, {"email": "x@y.com"}, {}).status_code == 403
    else:
        csrf = {}
    assert _post(anon, kind, company.pk, {"email": "x@y.com"}, csrf).status_code == 401

    no_terms = make_user(email="noterms@example.com")
    c_nt = _client()
    r_terms = _post(
        c_nt,
        kind,
        company.pk,
        {"email": "x@y.com"},
        _login_headers(c_nt, kind, no_terms, accept_terms=False),
    )
    assert r_terms.status_code == 403 and r_terms.json()["code"] == "terms_required"

    c_mem = _client()
    r_mem = _post(
        c_mem, kind, company.pk, {"email": "x@y.com"}, _login_headers(c_mem, kind, member)
    )
    assert r_mem.status_code == 403 and r_mem.json()["code"] == "company_owner_required"

    c_out = _client()
    assert (
        _post(
            c_out, kind, company.pk, {"email": "x@y.com"}, _login_headers(c_out, kind, outsider)
        ).status_code
        == 404
    )


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_invite_neutral_response_member_rejection_and_rate_limit(
    kind: str, settings: object
) -> None:
    settings.COMPANY_INVITE_RATE_IP_PER_HOUR = 3  # type: ignore[attr-defined]
    owner = make_user(email="owner@example.com")
    existing_account = make_user(email="registrado@example.com")
    company = create_company(owner, name="Planta Sur")
    client = _client("10.50.0.1")
    headers = _login_headers(client, kind, owner)

    r_member = _post(client, kind, company.pk, {"email": owner.email}, headers)
    assert (
        r_member.status_code == 400
        and r_member.json()["errors"]["email"][0]["code"] == "already_member"
    )

    r_known = _post(
        client, kind, company.pk, {"email": existing_account.email, "language": "en"}, headers
    )
    r_unknown = _post(
        client, kind, company.pk, {"email": "sin.cuenta@example.com", "language": "en"}, headers
    )
    assert r_known.status_code == r_unknown.status_code == 201
    assert r_known.json() == r_unknown.json() == {"message": "The invitation has been sent."}
    assert CompanyInvitation.objects.filter(company=company, status="pending").count() == 2

    r_limited = _post(client, kind, company.pk, {"email": "otro@example.com"}, headers)
    assert r_limited.status_code == 429 and int(r_limited.headers["Retry-After"]) > 0
    assert r_limited.json()["retry_after"] == int(r_limited.headers["Retry-After"])
