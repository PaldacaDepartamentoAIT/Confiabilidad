from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.tests.factories import make_user
from apps.companies.models import (
    Company,
    CompanyInvitation,
    CompanyMembership,
    invitation_token_hash,
)


def _create_invite(company: Company, owner: User, email: str, token: str) -> CompanyInvitation:
    return CompanyInvitation.objects.create(
        company=company,
        invited_by=owner,
        email=email,
        token_hash=invitation_token_hash(token),
    )


@pytest.mark.django_db
def test_company_invitation_defaults_and_token_hash() -> None:
    owner = make_user()
    company = Company.objects.create(name="Planta Norte", owner=owner)
    token = "raw-secret-token-value"
    digest = invitation_token_hash(token)

    before = timezone.now()
    inv = _create_invite(company, owner, "  Invitado@Example.COM ", token)
    after = timezone.now()

    assert inv.email == "invitado@example.com"
    assert inv.role == CompanyMembership.Role.MEMBER
    assert inv.status == CompanyInvitation.Status.PENDING and inv.locale == "es"
    assert len(digest) == 64 and digest != token and invitation_token_hash(token) == digest
    assert inv.accepted_at is None and inv.accepted_by is None
    assert before + timedelta(days=7) <= inv.expires_at <= after + timedelta(days=7)


@pytest.mark.django_db
def test_pending_uniqueness_replacement_and_cascade_delete() -> None:
    owner = make_user()
    first = Company.objects.create(name="Planta Uno", owner=owner)
    second = Company.objects.create(name="Planta Dos", owner=owner)
    old = _create_invite(first, owner, "ana@example.com", "t1")

    with pytest.raises(IntegrityError), transaction.atomic():
        _create_invite(first, owner, "ANA@EXAMPLE.COM", "t2")

    old.status = CompanyInvitation.Status.REPLACED
    old.save(update_fields=["status"])
    new_inv = _create_invite(first, owner, "ana@example.com", "t3")
    other = _create_invite(second, owner, "ana@example.com", "t4")
    assert new_inv.status == other.status == CompanyInvitation.Status.PENDING

    with pytest.raises(IntegrityError), transaction.atomic():
        _create_invite(second, owner, "dos@example.com", "t4")
    with pytest.raises(ValidationError):
        _create_invite(second, owner, "bad-email", "t5")

    first.delete()
    assert not CompanyInvitation.objects.filter(pk=new_inv.pk).exists()
