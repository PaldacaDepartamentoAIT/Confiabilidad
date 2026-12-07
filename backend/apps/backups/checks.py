import base64
import binascii
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.checks import Error, Tags, register
from django.utils.translation import gettext_lazy as _

KEY_BYTE_LENGTH = 32


def is_valid_key_entry(raw_entry: str) -> bool:
    """Validate `<key_id>:<base64_32bytes>` key format without touching disk."""
    entry = raw_entry.strip()
    if ":" not in entry:
        return False
    key_id, encoded_key = entry.split(":", 1)
    if not key_id.strip() or not encoded_key.strip():
        return False
    try:
        decoded = base64.b64decode(encoded_key.strip(), validate=True)
    except (binascii.Error, ValueError):
        return False
    return len(decoded) == KEY_BYTE_LENGTH


def _is_isolated_filesystem_dir(raw_dir: str) -> bool:
    candidate_str = raw_dir.strip()
    if not candidate_str:
        return False
    candidate = Path(candidate_str)
    if not candidate.is_absolute():
        return False
    app_root = Path(settings.BASE_DIR).resolve()
    resolved = candidate.resolve()
    return resolved != app_root and app_root not in resolved.parents


@register(Tags.security)
def check_backup_settings(app_configs: Any, **kwargs: Any) -> list[Error]:
    errors: list[Error] = []
    for legacy_entry in settings.BACKUP_ENCRYPTION_LEGACY_KEYS:
        if str(legacy_entry).strip() and not is_valid_key_entry(str(legacy_entry)):
            msg = _("Each BACKUP_ENCRYPTION_LEGACY_KEYS entry must use <key_id>:<base64_32bytes>.")
            errors.append(Error(msg, id="backups.E003"))  # type: ignore[arg-type]
            break

    if settings.DEBUG:
        return errors

    active_key = str(settings.BACKUP_ENCRYPTION_ACTIVE_KEY).strip()
    if not is_valid_key_entry(active_key):
        msg = _("BACKUP_ENCRYPTION_ACTIVE_KEY must be set to <key_id>:<base64_32bytes>.")
        errors.append(Error(msg, id="backups.E001"))  # type: ignore[arg-type]

    backend = str(settings.BACKUP_STORAGE_BACKEND).strip().lower()
    if backend == "s3":
        required = (
            str(settings.BACKUP_S3_BUCKET).strip(),
            str(settings.BACKUP_S3_ACCESS_KEY_ID).strip(),
            str(settings.BACKUP_S3_SECRET_ACCESS_KEY).strip(),
        )
        if not all(required):
            msg = _("BACKUP_S3_BUCKET, ACCESS_KEY_ID, and SECRET_ACCESS_KEY are required for s3.")
            errors.append(Error(msg, id="backups.E002"))  # type: ignore[arg-type]
    elif backend == "filesystem":
        if not _is_isolated_filesystem_dir(str(settings.BACKUP_LOCAL_DIR)):
            msg = _("BACKUP_LOCAL_DIR must be an absolute path outside BASE_DIR in production.")
            errors.append(Error(msg, id="backups.E002"))  # type: ignore[arg-type]
    else:
        msg = _("BACKUP_STORAGE_BACKEND must be 's3' or 'filesystem'.")
        errors.append(Error(msg, id="backups.E002"))  # type: ignore[arg-type]

    return errors
