import json
import secrets
from typing import Any

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.accounts.tests.factories import DEFAULT_PASSWORD, make_user
from apps.companies.api import messages
from apps.companies.models import Company
from apps.companies.services import create_company
from apps.consents.models import UserTerms
from apps.consents.tests.factories import publish_version
from apps.emails import locales


def _client() -> Client:
    ip = f"10.{secrets.randbelow(254) + 1}.{secrets.randbelow(254) + 1}.1"
    return Client(enforce_csrf_checks=True, REMOTE_ADDR=ip)


def _csrf(client: Client) -> str:
    client.get("/api/browser/v1/auth/session")
    return client.cookies["csrftoken"].value


def _login_headers(client: Client, kind: str, user: User, *, accept_terms: bool) -> dict[str, str]:
    if accept_terms:
        docs = publish_version()
        UserTerms.objects.create(user=user, terms=docs["es"])
    headers = {"X-CSRFToken": _csrf(client)} if kind == "browser" else {}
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


@pytest.mark.parametrize("language", locales.SUPPORTED)
@pytest.mark.parametrize("code", list(messages.ERRORS))
def test_company_error_codes_exist_in_all_languages(code: str, language: str) -> None:
    params = {"max": 100} if code in {"name_too_long", "description_too_long"} else None
    assert messages.error_text(code, language, params=params).strip()


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_companies_requires_session_and_terms(kind: str) -> None:
    client = _client()
    csrf = {"X-CSRFToken": _csrf(client)} if kind == "browser" else {}

    assert client.get(f"/api/{kind}/v1/companies").status_code == 401
    assert (
        client.post(
            f"/api/{kind}/v1/companies",
            data=json.dumps({"name": "Planta"}),
            content_type="application/json",
            headers=csrf,
        ).status_code
        == 401
    )

    user = make_user()
    headers = _login_headers(client, kind, user, accept_terms=False)

    no_terms_get = client.get(f"/api/{kind}/v1/companies", headers=headers)
    assert no_terms_get.status_code == 403
    assert no_terms_get.json()["code"] == "terms_required"

    no_terms_post = client.post(
        f"/api/{kind}/v1/companies",
        data=json.dumps({"name": "Planta"}),
        content_type="application/json",
        headers=headers,
    )
    assert no_terms_post.status_code == 403
    assert no_terms_post.json()["code"] == "terms_required"


@pytest.mark.django_db
def test_browser_post_requires_csrf() -> None:
    user = make_user()
    client = _client()
    _login_headers(client, "browser", user, accept_terms=True)

    resp = client.post(
        "/api/browser/v1/companies",
        data=json.dumps({"name": "Sin CSRF"}),
        content_type="application/json",
    )
    assert resp.status_code == 403


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_list_and_create_companies_in_both_clients(kind: str) -> None:
    user = make_user(email="owner@example.com", name="Ana")
    other = make_user(email="other@example.com")
    create_company(other, name="Ajena")
    create_company(user, name="Zeta")

    client = _client()
    headers = _login_headers(client, kind, user, accept_terms=True)

    created = client.post(
        f"/api/{kind}/v1/companies",
        data=json.dumps(
            {
                "name": "  Alfa  ",
                "description": "  # Planta Alfa\n\n- Linea **principal**  ",
            }
        ),
        content_type="application/json",
        headers=headers,
    )
    assert created.status_code == 201
    payload = created.json()
    assert payload["name"] == "Alfa"
    assert payload["description"] == "# Planta Alfa\n\n- Linea **principal**"
    assert payload["members"] == [{"name": "Ana", "email": "owner@example.com", "role": "owner"}]

    listed = client.get(f"/api/{kind}/v1/companies", headers=headers)
    assert listed.status_code == 200
    assert listed.json() == {
        "companies": [
            {"id": payload["id"], "name": "Alfa", "role": "owner"},
            {"id": Company.objects.get(name="Zeta").pk, "name": "Zeta", "role": "owner"},
        ]
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("body", "expected_key", "expected_code"),
    [
        ({}, "name", "required"),
        ({"name": "   "}, "name", "blank"),
        ({"name": "A" * 101}, "name", "name_too_long"),
        ({"name": "Ok", "extra": 1}, "extra", "unknown_field"),
        ({"name": "Ok", "properties": []}, "properties", "unknown_field"),
        ({"name": "Ok", "description": None}, "description", "null"),
        ({"name": "Ok", "description": 123}, "description", "invalid"),
        ({"name": "Ok", "description": "A" * 5001}, "description", "description_too_long"),
    ],
)
def test_create_company_validation_errors(
    body: dict[str, Any], expected_key: str, expected_code: str
) -> None:
    user = make_user()
    client = _client()
    headers = _login_headers(client, "app", user, accept_terms=True)

    resp = client.post(
        "/api/app/v1/companies",
        data=json.dumps(body),
        content_type="application/json",
        headers=headers,
    )
    assert resp.status_code == 400
    assert resp.json()["errors"][expected_key][0]["code"] == expected_code
    assert not Company.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize("language", locales.SUPPORTED)
def test_create_company_translates_errors_by_language(language: str) -> None:
    user = make_user()
    client = _client()
    headers = _login_headers(client, "app", user, accept_terms=True)

    resp = client.post(
        "/api/app/v1/companies",
        data=json.dumps(
            {
                "name": "Planta",
                "language": language,
                "description": "A" * 5001,
            }
        ),
        content_type="application/json",
        headers=headers,
    )
    assert resp.status_code == 400
    assert resp.json()["errors"]["description"][0] == {
        "code": "description_too_long",
        "message": messages.error_text("description_too_long", language, params={"max": 5000}),
    }


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_company_detail_endpoint_in_both_clients(kind: str) -> None:
    owner = make_user(email="owner@example.com", name="Ana")
    stranger = make_user(email="stranger@example.com")
    company = create_company(owner, name="Planta Norte", description="# Norte\n\nTexto")
    foreign = create_company(stranger, name="Ajena")

    client = _client()
    assert client.get(f"/api/{kind}/v1/companies/{company.pk}").status_code == 401

    no_terms = _login_headers(client, kind, owner, accept_terms=False)
    blocked = client.get(f"/api/{kind}/v1/companies/{company.pk}", headers=no_terms)
    assert blocked.status_code == 403
    assert blocked.json()["code"] == "terms_required"

    authed = _client()
    headers = _login_headers(authed, kind, owner, accept_terms=True)
    ok = authed.get(f"/api/{kind}/v1/companies/{company.pk}", headers=headers)
    assert ok.status_code == 200
    assert ok.json() == {
        "id": company.pk,
        "name": "Planta Norte",
        "description": "# Norte\n\nTexto",
        "members": [{"name": "Ana", "email": "owner@example.com", "role": "owner"}],
    }

    assert authed.get(f"/api/{kind}/v1/companies/{foreign.pk}", headers=headers).status_code == 404
    assert (
        authed.get(f"/api/{kind}/v1/companies/{company.pk + 1000}", headers=headers).status_code
        == 404
    )
