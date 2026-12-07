import json
import os
import subprocess
import sys
from collections.abc import Callable
from datetime import timedelta
from pathlib import Path

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from apps.accounts import conf


def test_defaults() -> None:
    assert conf.password_reset_rate_email_ip_interval() == timedelta(seconds=60)
    assert conf.password_reset_rate_email_ip_per_hour() == 5
    assert conf.password_reset_rate_ip_per_hour() == 20
    assert conf.password_reset_rate_flow_ip_per_hour() == 60
    assert settings.PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS == 3600.0


@override_settings(
    PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS=30,
    PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR=3,
    PASSWORD_RESET_RATE_IP_PER_HOUR=100,
    PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR=10,
)
def test_values_follow_settings() -> None:
    assert conf.password_reset_rate_email_ip_interval() == timedelta(seconds=30)
    assert conf.password_reset_rate_email_ip_per_hour() == 3
    assert conf.password_reset_rate_ip_per_hour() == 100
    assert conf.password_reset_rate_flow_ip_per_hour() == 10


BACKEND_DIR = Path(__file__).resolve().parents[3]
ENV_LIMITS = {
    "PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS": "90",
    "PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR": "4",
    "PASSWORD_RESET_RATE_IP_PER_HOUR": "50",
    "PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR": "40",
    "PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS": "1800.0",
}
_READ_SETTINGS = (
    "import json, django\n"
    "django.setup()\n"
    "from django.conf import settings\n"
    f"print(json.dumps({{name: getattr(settings, name) for name in {sorted(ENV_LIMITS)!r}}}))\n"
)


def test_limits_are_read_from_environment_variables() -> None:
    env = {**os.environ, **ENV_LIMITS, "DJANGO_SETTINGS_MODULE": "config.settings"}

    result = subprocess.run(
        [sys.executable, "-c", _READ_SETTINGS],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )

    assert json.loads(result.stdout.splitlines()[-1]) == {
        "PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS": 90,
        "PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR": 4,
        "PASSWORD_RESET_RATE_IP_PER_HOUR": 50,
        "PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR": 40,
        "PURGE_STALE_PASSWORD_RESETS_INTERVAL_SECONDS": 1800.0,
    }


@pytest.mark.parametrize(
    ("name", "reader"),
    [
        (
            "PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS",
            conf.password_reset_rate_email_ip_interval,
        ),
        ("PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR", conf.password_reset_rate_email_ip_per_hour),
        ("PASSWORD_RESET_RATE_IP_PER_HOUR", conf.password_reset_rate_ip_per_hour),
        ("PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR", conf.password_reset_rate_flow_ip_per_hour),
    ],
)
@pytest.mark.parametrize("value", [0, -1])
def test_rate_limit_below_one_is_a_configuration_error(
    name: str, reader: Callable[[], object], value: int
) -> None:
    with override_settings(**{name: value}):
        with pytest.raises(ImproperlyConfigured, match=name):
            reader()


@override_settings(
    PASSWORD_RESET_RATE_EMAIL_IP_INTERVAL_SECONDS=1,
    PASSWORD_RESET_RATE_EMAIL_IP_PER_HOUR=1,
    PASSWORD_RESET_RATE_IP_PER_HOUR=1,
    PASSWORD_RESET_RATE_FLOW_IP_PER_HOUR=1,
)
def test_rate_limits_of_one_are_valid() -> None:
    assert conf.password_reset_rate_email_ip_interval() == timedelta(seconds=1)
    assert conf.password_reset_rate_email_ip_per_hour() == 1
    assert conf.password_reset_rate_ip_per_hour() == 1
    assert conf.password_reset_rate_flow_ip_per_hour() == 1
