import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.accounts import throttling
from apps.accounts.api import messages
from apps.core import fingerprints

T0 = 1_000_000.0
HOUR = 3600


def _email_ip(
    email: str = "ana@x.com", ip: str = "192.0.2.1", at: float = T0
) -> throttling.Verdict:
    return throttling.check_password_reset_email_ip(email, ip, now=at)


def test_first_request_is_allowed() -> None:
    assert _email_ip() == throttling.Verdict(allowed=True, retry_after=0)


def test_same_email_and_ip_within_the_interval_waits_the_rest() -> None:
    _email_ip(at=T0)
    assert _email_ip(at=T0 + 20) == throttling.Verdict(allowed=False, retry_after=40)
    assert _email_ip(at=T0 + 60).allowed


def test_sixth_request_in_an_hour_waits_until_the_first_leaves_the_window() -> None:
    for minute in range(5):
        assert _email_ip(at=T0 + minute * 60).allowed
    assert _email_ip(at=T0 + 10 * 60) == throttling.Verdict(
        allowed=False, retry_after=HOUR - 10 * 60
    )
    assert _email_ip(at=T0 + HOUR).allowed


def test_email_is_normalized_and_cache_key_uses_fingerprint() -> None:
    _email_ip(email=" Ana@X.com ", ip="192.0.2.1", at=T0)
    assert not _email_ip(email="ana@x.com", ip="192.0.2.1", at=T0 + 1).allowed
    fingerprint = fingerprints.consent_email_fingerprint("ana@x.com")
    assert cache.get(f"password-reset-rate:email-ip:{fingerprint}:192.0.2.1") == [T0]
    assert cache.get("password-reset-rate:email-ip:ana@x.com:192.0.2.1") is None


def test_ip_limit_is_rejected_after_twenty_requests_in_an_hour() -> None:
    for second in range(20):
        assert throttling.check_password_reset_ip("192.0.2.1", now=T0 + second).allowed
    assert throttling.check_password_reset_ip("192.0.2.1", now=T0 + 30) == throttling.Verdict(
        allowed=False, retry_after=HOUR - 30
    )
    assert throttling.check_password_reset_ip("198.51.100.7", now=T0 + 30).allowed


def test_checking_ip_without_recording_and_recording_explicitly() -> None:
    for second in range(20):
        assert throttling.check_password_reset_ip(
            "192.0.2.1", now=T0 + second, record=False
        ).allowed
    for second in range(20):
        throttling.record_password_reset_ip("192.0.2.1", now=T0 + 100 + second)
    assert throttling.check_password_reset_ip(
        "192.0.2.1", now=T0 + 130, record=False
    ) == throttling.Verdict(allowed=False, retry_after=HOUR - 130)


def test_flow_ip_is_rejected_after_sixty_requests_in_an_hour() -> None:
    for second in range(60):
        assert throttling.check_password_reset_flow_ip("192.0.2.1", now=T0 + second).allowed
    assert throttling.check_password_reset_flow_ip("192.0.2.1", now=T0 + 600) == throttling.Verdict(
        allowed=False, retry_after=HOUR - 600
    )
    assert throttling.check_password_reset_flow_ip("192.0.2.1", now=T0 + HOUR).allowed


@override_settings(
    PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS=10,
    PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR=2,
    PASSWORD_RESET_RATE_IP_PER_HOUR=1,
    PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR=2,
)
def test_configured_limits_are_applied() -> None:
    assert _email_ip(at=T0).allowed
    assert _email_ip(at=T0 + 10).allowed
    assert not _email_ip(at=T0 + 20).allowed
    assert throttling.check_password_reset_ip("192.0.2.9", now=T0).allowed
    assert not throttling.check_password_reset_ip("192.0.2.9", now=T0 + 1).allowed
    assert throttling.check_password_reset_flow_ip("192.0.2.9", now=T0).allowed
    assert throttling.check_password_reset_flow_ip("192.0.2.9", now=T0 + 1).allowed
    assert not throttling.check_password_reset_flow_ip("192.0.2.9", now=T0 + 2).allowed


def test_password_reset_limits_are_independent_from_registration_limits() -> None:
    for second in range(20):
        throttling.check_ip("192.0.2.1", now=T0 + second)
    for second in range(60):
        throttling.check_flow_ip("192.0.2.1", now=T0 + second)
    throttling.check_email_ip("ana@x.com", "192.0.2.1", now=T0)

    assert throttling.check_password_reset_ip("192.0.2.1", now=T0 + 1).allowed
    assert throttling.check_password_reset_flow_ip("192.0.2.1", now=T0 + 1).allowed
    assert throttling.check_password_reset_email_ip("ana@x.com", "192.0.2.1", now=T0 + 1).allowed


@pytest.mark.parametrize("variant", ["ısis@example.com", "iſis@example.com", "ıſıſ@example.com"])
def test_email_variants_share_the_limit(variant: str) -> None:
    assert _email_ip(email="isis@example.com", at=T0).allowed
    assert _email_ip(email=variant, at=T0 + 1) == throttling.Verdict(allowed=False, retry_after=59)


@pytest.mark.parametrize("language", ["es", "pt-BR", "en"])
def test_password_reset_neutral_text_exists_for_all_languages(language: str) -> None:
    text = messages.password_reset_neutral_text(language)
    assert isinstance(text, str) and len(text) > 10
