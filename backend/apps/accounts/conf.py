from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.translation import gettext_lazy as _


def max_failed_attempts() -> int:
    return int(settings.REGISTRATION_MAX_FAILED_ATTEMPTS)


def code_ttl() -> timedelta:
    return timedelta(minutes=settings.REGISTRATION_CODE_TTL_MINUTES)


def grace_period() -> timedelta:
    return timedelta(minutes=settings.REGISTRATION_GRACE_MINUTES)


def max_lifetime() -> timedelta:
    return timedelta(minutes=settings.REGISTRATION_MAX_LIFETIME_MINUTES)


def pwned_timeout() -> float:
    return float(settings.PWNED_PASSWORDS_TIMEOUT_SECONDS)


def start_retry_window() -> timedelta:
    return timedelta(minutes=settings.REGISTRATION_START_RETRY_MINUTES)


def rate_email_ip_interval() -> timedelta:
    return timedelta(seconds=_at_least_one("REGISTRATION_RATE_EMAIL_IP_INTERVAL_SECONDS"))


def rate_email_ip_per_hour() -> int:
    return _at_least_one("REGISTRATION_RATE_EMAIL_IP_PER_HOUR")


def rate_ip_per_hour() -> int:
    return _at_least_one("REGISTRATION_RATE_IP_PER_HOUR")


def resend_interval() -> timedelta:
    return timedelta(seconds=_at_least_one("REGISTRATION_RESEND_INTERVAL_SECONDS"))


def max_resends() -> int:
    return _at_least_one("REGISTRATION_MAX_RESENDS")


def rate_flow_ip_per_hour() -> int:
    return _at_least_one("REGISTRATION_RATE_FLOW_IP_PER_HOUR")


def purge_after() -> timedelta:
    return timedelta(hours=_at_least_one("REGISTRATION_PURGE_AFTER_HOURS"))


def login_max_failed_attempts() -> int:
    return _at_least_one("LOGIN_MAX_FAILED_ATTEMPTS")


def login_lockout_window() -> timedelta:
    return timedelta(minutes=_at_least_one("LOGIN_LOCKOUT_MINUTES"))


def login_rate_ip_per_minute() -> int:
    return _at_least_one("LOGIN_RATE_IP_PER_MINUTE")


def session_activity_update_interval() -> timedelta:
    return timedelta(seconds=_at_least_one("SESSION_ACTIVITY_UPDATE_INTERVAL_SECONDS"))


def session_lifetime() -> timedelta:
    return timedelta(days=_at_least_one("SESSION_LIFETIME_DAYS"))


def password_change_max_failed_attempts() -> int:
    return _at_least_one("PASSWORD_CHANGE_MAX_FAILED_ATTEMPTS")


def password_change_attempt_window() -> timedelta:
    return timedelta(minutes=_at_least_one("PASSWORD_CHANGE_ATTEMPT_WINDOW_MINUTES"))


def password_change_lockout_duration() -> timedelta:
    return timedelta(minutes=_at_least_one("PASSWORD_CHANGE_LOCKOUT_MINUTES"))


def account_disable_max_failed_attempts() -> int:
    return _at_least_one("ACCOUNT_DISABLE_MAX_FAILED_ATTEMPTS")


def account_disable_attempt_window() -> timedelta:
    return timedelta(minutes=_at_least_one("ACCOUNT_DISABLE_ATTEMPT_WINDOW_MINUTES"))


def account_disable_lockout_duration() -> timedelta:
    return timedelta(minutes=_at_least_one("ACCOUNT_DISABLE_LOCKOUT_MINUTES"))


def account_disable_retention_months() -> int:
    return _at_least_one("ACCOUNT_DISABLE_RETENTION_MONTHS")


def password_reset_rate_email_ip_interval() -> timedelta:
    return timedelta(seconds=_at_least_one("PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS"))


def password_reset_rate_email_ip_per_hour() -> int:
    return _at_least_one("PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR")


def password_reset_rate_ip_per_hour() -> int:
    return _at_least_one("PASSWORD_RESET_RATE_IP_PER_HOUR")


def password_reset_rate_flow_ip_per_hour() -> int:
    return _at_least_one("PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR")


def _at_least_one(name: str) -> int:
    # Un límite de 0 no tiene significado definido: es un error de configuración, no un cierre.
    value = int(getattr(settings, name))
    if value < 1:
        raise ImproperlyConfigured(
            _("%(name)s must be at least 1 (got %(value)d).") % {"name": name, "value": value}
        )
    return value
