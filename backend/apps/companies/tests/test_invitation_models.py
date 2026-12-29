from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.tests.factories import make_user
from apps.companies.models import (
    Company,
    CompanyInvitation,
    CompanyMembership,
    invitation_token_hash,
)


@pytest.mark.django_db
def test_company_invitation_defaults_and_token_hash() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Norte", owner=owner)
    token = "raw-secret-token-value"
    digest = invitation_token_hash(token)

    before = timezone.now()
    invitation = CompanyInvitation.objects.create(
        company=company,
        invited_by=owner,
        email="  Invitado@Example.COM ",
        token_hash=digest,
    )
    after = timezone.now()

    assert invitation.email == "invitado@example.com"
    assert invitation.role == CompanyMembership.Role.MEMBER
    assert invitation.status == CompanyInvitation.Status.PENDING
    assert invitation.locale == "es"
    assert invitation.token_hash == digest
    assert len(digest) == 64
    assert digest != token
    assert invitation_token_hash(token) == digest
    assert invitation.accepted_at is None
    assert invitation.accepted_by is None
    expected_min = before + timedelta(days=7)
    expected_max = after + timedelta(days=7)
    assert expected_min <= invitation.expires_at <= expected_max


@pytest.mark.django_db
def test_only_one_pending_invitation_per_company_and_email_case_insensitive() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Sur", owner=owner)
    CompanyInvitation.objects.create(
        company=company,
        invited_by=owner,
        email="ana@example.com",
        token_hash=invitation_token_hash("token-1"),
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyInvitation.objects.create(
            company=company,
            invited_by=owner,
            email="ANA@EXAMPLE.COM",
            token_hash=invitation_token_hash("token-2"),
        )


@pytest.mark.django_db
def test_new_pending_invitation_allowed_after_replaced_or_accepted_and_across_companies() -> None:
    owner = make_user()
    first = Company.objects.create(name="Planta Uno", owner=owner)
    second = Company.objects.create(name="Planta Dos", owner=owner)

    old = CompanyInvitation.objects.create(
        company=first,
        invited_by=owner,
        email="ana@example.com",
        token_hash=invitation_token_hash("token-a"),
    )
    old.status = CompanyInvitation.Status.REPLACED
    old.save(update_fields=["status"])

    replacement = CompanyInvitation.objects.create(
        company=first,
        invited_by=owner,
        email="ana@example.com",
        token_hash=invitation_token_hash("token-b"),
    )
    other_company_invite = CompanyInvitation.objects.create(
        company=second,
        invited_by=owner,
        email="ana@example.com",
        token_hash=invitation_token_hash("token-c"),
    )

    assert replacement.status == CompanyInvitation.Status.PENDING
    assert other_company_invite.status == CompanyInvitation.Status.PENDING


@pytest.mark.django_db
def test_token_hash_is_unique_and_invalid_email_rejected_and_cascade_deletes() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Este", owner=owner)
    shared_hash = invitation_token_hash("token-dup")
    CompanyInvitation.objects.create(
        company=company,
        invited_by=owner,
        email="uno@example.com",
        token_hash=shared_hash,
    )

    with pytest.raises(IntegrityError), transaction.atomic():
        CompanyInvitation.objects.create(
            company=company,
            invited_by=owner,
            email="dos@example.com",
            token_hash=shared_hash,
        )

    with pytest.raises(ValidationError):
        CompanyInvitation.objects.create(
            company=company,
            invited_by=owner,
            email="no-es-un-correo",
            token_hash=invitation_token_hash("token-bad-email"),
        )

    company.delete()
    assert CompanyInvitation.objects.count() == 0
