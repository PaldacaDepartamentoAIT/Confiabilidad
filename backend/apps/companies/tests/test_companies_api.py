import json
import secrets
from typing import Any

import pytest
from django.test import Client

from apps.accounts.models import User
from apps.accounts.tests.factories import DEFAULT_PASSWORD, make_user
from apps.companies.api import messages
from apps.companies.models import Company
from apps.companies.services import PropertyInput, create_company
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
    params = {"max": 100} if code in {"name_too_long", "value_too_long"} else None
    assert messages.error_text(code, language, params=params).strip()


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_companies_requires_session_and_terms(kind: str) -> None:
    client = _client()
    csrf = {"X-CSRFToken": _csrf(client)} if kind == "browser" else {}

    unauth_get = client.get(f"/api/{kind}/v1/companies")
    assert unauth_get.status_code == 401

    unauth_post = client.post(
        f"/api/{kind}/v1/companies",
        data=json.dumps({"name": "Planta"}),
        content_type="application/json",
        headers=csrf,
    )
    assert unauth_post.status_code == 401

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
                "properties": [
                    {"name": "ubicacion", "type": "string", "value": "Valencia"},
                    {"name": "empleados", "type": "int", "value": 25},
                    {"name": "area", "type": "float", "value": 12.5},
                    {"name": "correo", "type": "email", "value": "planta@example.com"},
                    {"name": "web", "type": "link", "value": "https://planta.example.com"},
                ],
            }
        ),
        content_type="application/json",
        headers=headers,
    )
    assert created.status_code == 201
    payload = created.json()
    assert payload["name"] == "Alfa"
    assert [(p["name"], p["type"], p["value"]) for p in payload["properties"]] == [
        ("ubicacion", "string", "Valencia"),
        ("empleados", "int", 25),
        ("area", "float", 12.5),
        ("correo", "email", "planta@example.com"),
        ("web", "link", "https://planta.example.com"),
    ]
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
        (
            {"name": "Ok", "properties": [{"name": "a", "type": "string", "value": "x", "x": 1}]},
            "properties.0.x",
            "unknown_field",
        ),
        (
            {
                "name": "Ok",
                "properties": [
                    {"name": "a", "type": "string", "value": "1"},
                    {"name": "a", "type": "string", "value": "2"},
                ],
            },
            "properties.1.name",
            "duplicate_property_name",
        ),
        (
            {"name": "Ok", "properties": [{"name": "a", "type": "date", "value": "2026-01-01"}]},
            "properties.0.type",
            "unknown_property_type",
        ),
        (
            {"name": "Ok", "properties": [{"name": "n", "type": "int", "value": True}]},
            "properties.0.value",
            "invalid_int",
        ),
        (
            {"name": "Ok", "properties": [{"name": "n", "type": "int", "value": 2_147_483_648}]},
            "properties.0.value",
            "int_out_of_range",
        ),
        (
            {"name": "Ok", "properties": [{"name": "c", "type": "email", "value": "bad"}]},
            "properties.0.value",
            "invalid_email",
        ),
        (
            {
                "name": "Ok",
                "properties": [{"name": "w", "type": "link", "value": "javascript:alert(1)"}],
            },
            "properties.0.value",
            "url_scheme_not_allowed",
        ),
        (
            {"name": "Ok", "properties": [{"name": "t", "type": "string", "value": "A" * 501}]},
            "properties.0.value",
            "value_too_long",
        ),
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
    errors = resp.json()["errors"]
    assert errors[expected_key][0]["code"] == expected_code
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
                "properties": [{"name": "n", "type": "int", "value": "no"}],
            }
        ),
        content_type="application/json",
        headers=headers,
    )
    assert resp.status_code == 400
    assert resp.json()["errors"]["properties.0.value"][0] == {
        "code": "invalid_int",
        "message": messages.error_text("invalid_int", language),
    }


@pytest.mark.django_db
@pytest.mark.parametrize("kind", ["browser", "app"])
def test_company_detail_endpoint_in_both_clients(kind: str) -> None:
    owner = make_user(email="owner@example.com", name="Ana")
    stranger = make_user(email="stranger@example.com")
    company = create_company(
        owner,
        name="Planta Norte",
        properties=[PropertyInput(name="ubicacion", type="string", value="Valencia")],
    )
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
        "properties": [
            {
                "id": company.properties.get().pk,
                "name": "ubicacion",
                "type": "string",
                "value": "Valencia",
            }
        ],
        "members": [{"name": "Ana", "email": "owner@example.com", "role": "owner"}],
    }

    assert authed.get(f"/api/{kind}/v1/companies/{foreign.pk}", headers=headers).status_code == 404
    assert (
        authed.get(f"/api/{kind}/v1/companies/{company.pk + 1000}", headers=headers).status_code
        == 404
    )
