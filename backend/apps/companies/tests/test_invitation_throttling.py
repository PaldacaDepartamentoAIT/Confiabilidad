from datetime import timedelta

import pytest
from django.conf import settings as django_settings
from django.core.cache import cache
from django.utils import timezone

from apps.companies.models import default_invitation_expiry
from apps.companies.throttling import check_invite_ip


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    cache.clear()


def test_default_settings_for_company_invitations() -> None:
    assert django_settings.COMPANY_INVITATION_EXPIRY_DAYS == 7
    assert django_settings.COMPANY_INVITE_RATE_IP_PER_HOUR == 60


def test_invitation_expiry_uses_configured_days(settings: object) -> None:
    settings.COMPANY_INVITATION_EXPIRY_DAYS = 14  # type: ignore[attr-defined]
    before = timezone.now()
    expiry = default_invitation_expiry()
    after = timezone.now()
    assert before + timedelta(days=14) <= expiry <= after + timedelta(days=14)


def test_invite_rate_limit_allows_up_to_limit_returns_retry_after_and_resets_after_hour(
    settings: object,
) -> None:
    settings.COMPANY_INVITE_RATE_IP_PER_HOUR = 3  # type: ignore[attr-defined]
    t0 = 1_000_000.0

    assert check_invite_ip("10.0.0.1", now=t0).allowed is True
    assert check_invite_ip("10.0.0.1", now=t0 + 10).allowed is True
    assert check_invite_ip("10.0.0.1", now=t0 + 20).allowed is True

    blocked = check_invite_ip("10.0.0.1", now=t0 + 30)
    assert blocked.allowed is False
    assert blocked.retry_after == 3570

    # Otra IP mantiene su propio cupo.
    assert check_invite_ip("10.0.0.2", now=t0 + 30).allowed is True

    # Pasada la hora desde el primer intento, vuelve a permitir.
    assert check_invite_ip("10.0.0.1", now=t0 + 3600).allowed is True
