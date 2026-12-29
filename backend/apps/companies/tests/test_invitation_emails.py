import logging
import smtplib
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

import pytest
from django.core import mail
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from apps.accounts.tests.factories import make_user
from apps.companies.invitation_emails import (
    compose_invitation_email,
    deliver_invitation_email,
    invitation_link,
)
from apps.companies.invitations import create_invitation
from apps.companies.models import CompanyInvitation
from apps.companies.services import create_company
from apps.companies.tasks import send_invitation_email


def test_invitation_link_places_token_in_fragment(settings: object) -> None:
    settings.FRONTEND_BASE_URL = "https://app.ejemplo.com/"  # type: ignore[attr-defined]
    assert invitation_link("tok-123") == "https://app.ejemplo.com/companies/invite#tok-123"


@pytest.mark.parametrize(
    ("locale", "expected_subject"),
    [
        ("es", "Invitación a Planta Norte"),
        ("pt-BR", "Convite para Planta Norte"),
        ("en", "Invitation to Planta Norte"),
    ],
)
def test_compose_invitation_email_localized_without_newlines_in_subject(
    settings: object, locale: str, expected_subject: str
) -> None:
    settings.FRONTEND_BASE_URL = "https://app.ejemplo.com"  # type: ignore[attr-defined]
    subject, body = compose_invitation_email(
        locale=locale, company_name="Planta\nNorte", raw_token="tok-abc"
    )
    assert subject == expected_subject
    assert "Planta Norte" in body
    assert "https://app.ejemplo.com/companies/invite#tok-abc" in body


@pytest.mark.django_db
def test_deliver_skips_inactive_expired_or_wrong_token_and_sends_pending(settings: object) -> None:
    settings.FRONTEND_BASE_URL = "https://app.ejemplo.com"  # type: ignore[attr-defined]
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Sur")
    first = create_invitation(owner, company.pk, email="ana@example.com", locale="en")
    second = create_invitation(owner, company.pk, email="ana@example.com", locale="es")

    assert deliver_invitation_email(first.invitation.pk, first.raw_token) is False
    assert deliver_invitation_email(second.invitation.pk, "wrong-token") is False
    assert len(mail.outbox) == 0

    assert deliver_invitation_email(second.invitation.pk, second.raw_token) is True
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["ana@example.com"]
    assert "Planta Sur" in mail.outbox[0].body
    assert f"#{second.raw_token}" in mail.outbox[0].body

    second.invitation.expires_at = timezone.now() - timedelta(minutes=1)
    second.invitation.save(update_fields=["expires_at"])
    assert deliver_invitation_email(second.invitation.pk, second.raw_token) is False


@pytest.mark.django_db
def test_celery_task_retries_temporary_error_and_drops_permanent_without_logging_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Este")
    created = create_invitation(owner, company.pk, email="ana@example.com")

    temp_err = OSError(f"temp failure for {created.raw_token}")
    with (
        patch("apps.companies.tasks.deliver_invitation_email", side_effect=temp_err),
        patch.object(
            send_invitation_email, "retry", side_effect=RuntimeError("retried")
        ) as retry_mock,
    ):
        with pytest.raises(RuntimeError, match="retried"):
            send_invitation_email.run(created.invitation.pk, created.raw_token)
        retry_mock.assert_called_once()
        assert retry_mock.call_args.kwargs["countdown"] == 30

    perm_err = smtplib.SMTPRecipientsRefused(
        {"ana@example.com": (550, f"rejected {created.raw_token}".encode())}
    )
    with (
        caplog.at_level(logging.WARNING),
        patch("apps.companies.tasks.deliver_invitation_email", side_effect=perm_err),
    ):
        assert send_invitation_email.run(created.invitation.pk, created.raw_token) is False
    assert created.raw_token not in caplog.text
    assert CompanyInvitation.objects.filter(pk=created.invitation.pk).exists()


@pytest.mark.django_db(transaction=True)
def test_create_invitation_queues_email_only_after_commit_and_cli_passes_locale(
    settings: object,
) -> None:
    settings.FRONTEND_BASE_URL = "https://app.ejemplo.com"  # type: ignore[attr-defined]
    owner = make_user(email="owner@example.com")
    company = create_company(owner, name="Planta Sur")

    with patch("apps.companies.invitation_emails.queue_invitation_email") as queue_mock:
        try:
            with transaction.atomic():
                create_invitation(owner, company.pk, email="falla@example.com", locale="en")
                raise RuntimeError("abort")
        except RuntimeError:
            pass
        queue_mock.assert_not_called()

    with patch("apps.companies.invitation_emails.queue_invitation_email") as queue_mock:
        out = StringIO()
        call_command(
            "company",
            "invite",
            "--company-id",
            str(company.pk),
            "--owner",
            owner.email,
            "--email",
            "ana@example.com",
            "--locale",
            "pt-BR",
            stdout=out,
        )
        queue_mock.assert_called_once()
        inv_id, token = queue_mock.call_args.args
        assert deliver_invitation_email(inv_id, token) is True
        assert mail.outbox[0].subject == "Convite para Planta Sur"
