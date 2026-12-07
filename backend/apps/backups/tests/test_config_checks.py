import base64
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import override_settings

from apps.backups.checks import check_backup_settings


def _valid_key(key_id: str, byte_val: int = 1) -> str:
    raw = bytes([byte_val]) * 32
    return f"{key_id}:{base64.b64encode(raw).decode('ascii')}"


def test_backups_app_and_defaults_are_configured() -> None:
    assert "apps.backups" in settings.INSTALLED_APPS
    assert settings.BACKUP_SCHEDULE_INTERVAL_SECONDS == 86400.0
    assert settings.BACKUP_RESTORE_TEST_INTERVAL_SECONDS == 604800.0
    assert settings.BACKUP_WINDOW_CHECK_INTERVAL_SECONDS == 3600.0
    assert settings.BACKUP_RETENTION_DAILY == 7
    assert settings.BACKUP_RETENTION_WEEKLY == 4
    assert settings.BACKUP_RETENTION_MONTHLY == 3

    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import os; os.environ['DJANGO_SETTINGS_MODULE']='config.settings'; "
                "from django.conf import settings; "
                "print(settings.BACKUP_SCHEDULE_INTERVAL_SECONDS, "
                "settings.CELERY_BEAT_SCHEDULE['backups-run-automatic']['schedule'])"
            ),
        ],
        env={**os.environ, "BACKUP_SCHEDULE_INTERVAL_SECONDS": "120"},
        check=True,
        capture_output=True,
        text=True,
    )
    assert proc.stdout.strip() == "120.0 120.0"


def test_check_backup_settings_allows_dev_defaults_when_debug_true() -> None:
    with override_settings(DEBUG=True):
        assert check_backup_settings(None) == []


def test_check_backup_settings_requires_valid_active_key_in_production() -> None:
    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY="",
        BACKUP_ENCRYPTION_LEGACY_KEYS=[],
        BACKUP_STORAGE_BACKEND="s3",
        BACKUP_S3_BUCKET="prod-backups",
        BACKUP_S3_ACCESS_KEY_ID="ak",
        BACKUP_S3_SECRET_ACCESS_KEY="sk",
    ):
        ids = {err.id for err in check_backup_settings(None)}
        assert "backups.E001" in ids

    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY="broken-format",
        BACKUP_ENCRYPTION_LEGACY_KEYS=[],
        BACKUP_STORAGE_BACKEND="s3",
        BACKUP_S3_BUCKET="prod-backups",
        BACKUP_S3_ACCESS_KEY_ID="ak",
        BACKUP_S3_SECRET_ACCESS_KEY="sk",
    ):
        ids = {err.id for err in check_backup_settings(None)}
        assert "backups.E001" in ids


def test_check_backup_settings_requires_isolated_storage_in_production() -> None:
    inside_app = str(Path(settings.BASE_DIR) / "local_backups")
    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY=_valid_key("k1"),
        BACKUP_ENCRYPTION_LEGACY_KEYS=[],
        BACKUP_STORAGE_BACKEND="s3",
        BACKUP_S3_BUCKET="",
        BACKUP_S3_ACCESS_KEY_ID="",
        BACKUP_S3_SECRET_ACCESS_KEY="",
    ):
        ids = {err.id for err in check_backup_settings(None)}
        assert "backups.E002" in ids

    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY=_valid_key("k1"),
        BACKUP_ENCRYPTION_LEGACY_KEYS=[],
        BACKUP_STORAGE_BACKEND="filesystem",
        BACKUP_LOCAL_DIR=inside_app,
    ):
        ids = {err.id for err in check_backup_settings(None)}
        assert "backups.E002" in ids


def test_check_backup_settings_validates_legacy_keys_and_passes_when_valid() -> None:
    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY=_valid_key("k2", 2),
        BACKUP_ENCRYPTION_LEGACY_KEYS=["bad-entry"],
        BACKUP_STORAGE_BACKEND="s3",
        BACKUP_S3_BUCKET="prod-backups",
        BACKUP_S3_ACCESS_KEY_ID="ak",
        BACKUP_S3_SECRET_ACCESS_KEY="sk",
    ):
        ids = {err.id for err in check_backup_settings(None)}
        assert "backups.E003" in ids

    with override_settings(
        DEBUG=False,
        BACKUP_ENCRYPTION_ACTIVE_KEY=_valid_key("k2", 2),
        BACKUP_ENCRYPTION_LEGACY_KEYS=[_valid_key("k1", 1)],
        BACKUP_STORAGE_BACKEND="s3",
        BACKUP_S3_BUCKET="prod-backups",
        BACKUP_S3_ACCESS_KEY_ID="ak",
        BACKUP_S3_SECRET_ACCESS_KEY="sk",
    ):
        assert check_backup_settings(None) == []
