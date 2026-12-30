import json
import secrets
from datetime import timedelta
from typing import Any

import pytest
from django.test import Client
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.factories import DEFAULT_PASSWORD, make_user
from apps.companies.invitations import create_invitation
from apps.companies.models import CompanyMembership
from apps.companies.services import create_company
from apps.consents.models import Terms, UserTerms
from apps.consents.tests.factories import publish_version


def _client() -> Client:
    ip = f"10.{secrets.randbelow(254) + 1}.{secrets.randbelow(254) + 1}.1"
    return Client(enforce_csrf_checks=True, REMOTE_ADDR=ip)


def _csrf(client: Client) -> dict[str, str]:
    client.get("/api/browser/v1/auth/session")
    return {"X-CSRFToken": client.cookies["csrftoken"].value}


def _login_headers(
    client: Client, kind: str, user: User, *, accept_terms: bool = True
) -> dict[str, str]:
    if accept_terms:
        terms = (
            Terms.objects.filter(kind=Terms.Kind.TERMS, locale="es")
            .order_by("-published_at")
            .first()
        )
        if terms is None:
            terms = publish_version()["es"]
        UserTerms.objects.create(user=user, terms=terms)
    headers = _csrf(client) if kind == "browser" else {}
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
    client: Client, kind: str, action: str, payload: dict[str, Any], headers: dict[str, str]
) -> Any:
    return client.post(
        f"/api/{kind}/v1/companies/invitations/{action}",
        data=json.dumps(payload),
        content_type="application/json",
        headers=headers,
    )


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_public_check_validates_without_leaking_email_and_rejects_bad_tokens(kind: str) -> None:
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Norte")
    old = create_invitation(owner, company.pk, email="ana@example.com")
    current = create_invitation(owner, company.pk, email="ana@example.com")

    client = _client()
    if kind == "browser":
        assert (
            _post(client, "browser", "check", {"token": current.raw_token}, {}).status_code == 403
        )
        headers = _csrf(client)
    else:
        headers = {}

    ok = _post(client, kind, "check", {"token": current.raw_token}, headers)
    assert ok.status_code == 200 and ok.json() == {"valid": True}

    for bad in (old.raw_token, "unknown-token"):
        res = _post(client, kind, "check", {"token": bad, "language": "en"}, headers)
        assert res.status_code == 404 and res.json()["code"] == "invitation_invalid"

    current.invitation.expires_at = timezone.now() - timedelta(minutes=1)
    current.invitation.save(update_fields=["expires_at"])
    assert _post(client, kind, "check", {"token": current.raw_token}, headers).status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_accept_requires_auth_terms_matching_email_and_handles_reopen(kind: str) -> None:
    owner = make_user(email="owner@example.com")
    invited = make_user(email="Invitado@Example.com")
    other = make_user(email="otro@example.com")
    company = create_company(owner, name="Planta Sur")
    created = create_invitation(owner, company.pk, email="invitado@example.com")

    anon = _client()
    anon_headers = _csrf(anon) if kind == "browser" else {}
    assert (
        _post(anon, kind, "accept", {"token": created.raw_token}, anon_headers).status_code == 401
    )

    c_nt = _client()
    h_nt = _login_headers(c_nt, kind, invited, accept_terms=False)
    r_nt = _post(c_nt, kind, "accept", {"token": created.raw_token}, h_nt)
    assert r_nt.status_code == 403 and r_nt.json()["code"] == "terms_required"

    c_other = _client()
    h_other = _login_headers(c_other, kind, other)
    r_mismatch = _post(
        c_other, kind, "accept", {"token": created.raw_token, "language": "en"}, h_other
    )
    assert (
        r_mismatch.status_code == 403 and r_mismatch.json()["code"] == "invitation_email_mismatch"
    )

    c_inv = _client()
    h_inv = _login_headers(c_inv, kind, invited)
    r_ok = _post(c_inv, kind, "accept", {"token": created.raw_token}, h_inv)
    assert r_ok.status_code == 200
    assert r_ok.json() == {
        "company_id": company.pk,
        "company_name": "Planta Sur",
        "role": "member",
        "already_member": False,
    }
    assert CompanyMembership.objects.filter(company=company, user=invited, role="member").exists()

    # Reapertura idempotente para quien ya aceptó; check pasa a 404 y otro usuario recibe 404.
    r_reopen = _post(c_inv, kind, "accept", {"token": created.raw_token}, h_inv)
    assert r_reopen.status_code == 200 and r_reopen.json()["already_member"] is True
    assert _post(anon, kind, "check", {"token": created.raw_token}, anon_headers).status_code == 404
    assert _post(c_other, kind, "accept", {"token": created.raw_token}, h_other).status_code == 404
