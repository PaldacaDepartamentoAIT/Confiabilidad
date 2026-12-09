import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class _KeyPolicy:
    current: Callable[[], str]
    previous_in_transition: Callable[[], str | None]


def _code_key() -> str:
    key = str(settings.REGISTRATION_CODE_SECRET)
    if not key.strip():
        raise ImproperlyConfigured(_("REGISTRATION_CODE_SECRET must not be empty."))
    previous = str(settings.REGISTRATION_CODE_SECRET_PREVIOUS)
    if previous and not previous.strip():
        raise ImproperlyConfigured(_("REGISTRATION_CODE_SECRET_PREVIOUS must not be blank."))
    if key == previous:
        raise ImproperlyConfigured(
            _("REGISTRATION_CODE_SECRET_PREVIOUS must differ from REGISTRATION_CODE_SECRET.")
        )
    return key


def _previous_code_key_in_transition() -> str | None:
    raw_rotated_at = settings.REGISTRATION_CODE_SECRET_ROTATED_AT
    if not raw_rotated_at:
        return None
    invalid_date = ImproperlyConfigured(
        _("REGISTRATION_CODE_SECRET_ROTATED_AT must be an ISO 8601 datetime with a timezone.")
    )
    try:
        rotated_at = parse_datetime(raw_rotated_at)
    except ValueError as error:
        raise invalid_date from error
    if rotated_at is None or rotated_at.tzinfo is None:
        raise invalid_date
    if rotated_at > timezone.now():
        raise ImproperlyConfigured(
            _("REGISTRATION_CODE_SECRET_ROTATED_AT must not be in the future.")
        )
    previous = settings.REGISTRATION_CODE_SECRET_PREVIOUS
    if not previous:
        return None
    transition = timedelta(minutes=settings.REGISTRATION_SECRET_TRANSITION_MINUTES)
    if timezone.now() > rotated_at + transition:
        return None
    return str(previous)


_CODE_KEYS = _KeyPolicy(_code_key, _previous_code_key_in_transition)


def _consent_key() -> str:
    key = str(settings.CONSENT_EMAIL_HASH_SECRET)
    if not key.strip():
        raise ImproperlyConfigured(_("CONSENT_EMAIL_HASH_SECRET must not be empty."))
    return key


# Las huellas de consentimiento son pruebas permanentes: su clave nunca rota (S-09).
_CONSENT_KEYS = _KeyPolicy(_consent_key, lambda: None)


def _sign(key: str, message: str) -> str:
    return hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()


def _matches(keys: _KeyPolicy, message: str, fingerprint: str) -> bool:
    # La clave anterior se lee siempre para que una configuración rota falle en cada comprobación.
    previous = keys.previous_in_transition()
    if hmac.compare_digest(_sign(keys.current(), message), fingerprint):
        return True
    return previous is not None and hmac.compare_digest(_sign(previous, message), fingerprint)


def _code_message(purpose: str, public_id: str, code: str) -> str:
    return f"{purpose}:{public_id}:{code}"


def code_fingerprint(purpose: str, public_id: str, code: str) -> str:
    return _sign(_CODE_KEYS.current(), _code_message(purpose, public_id, code))


def code_matches(purpose: str, public_id: str, code: str, fingerprint: str) -> bool:
    return _matches(_CODE_KEYS, _code_message(purpose, public_id, code), fingerprint)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _account_message(email: str, password_hash: str) -> str:
    return f"password_reset_account:{_normalize_email(email)}:{password_hash}"


def account_stamp(email: str, password_hash: str) -> str:
    return _sign(_CODE_KEYS.current(), _account_message(email, password_hash))


def account_stamp_matches(stamp: str, email: str, password_hash: str) -> bool:
    return _matches(_CODE_KEYS, _account_message(email, password_hash), stamp)


def consent_email_fingerprint(email: str) -> str:
    return _sign(_CONSENT_KEYS.current(), _normalize_email(email))


def consent_email_matches(email: str, fingerprint: str) -> bool:
    return _matches(_CONSENT_KEYS, _normalize_email(email), fingerprint)


# Máscara reversible del código de un correo pendiente (RF-011): no es una huella, se deshace con
# su clave. La integridad la da la huella del código al entregarlo (S-10).
_CODE_SPACE = 10**6


def _mask_key() -> str:
    key = str(settings.EMAIL_CODE_SECRET)
    if not key.strip():
        raise ImproperlyConfigured(_("EMAIL_CODE_SECRET must not be empty."))
    if key == str(settings.REGISTRATION_CODE_SECRET):
        raise ImproperlyConfigured(
            _("EMAIL_CODE_SECRET must differ from REGISTRATION_CODE_SECRET.")
        )
    return key


def _mask(nonce: str) -> int:
    return int(_sign(_mask_key(), f"email_code_mask:{nonce}"), 16) % _CODE_SPACE


def mask_code(code: str) -> tuple[int, str]:
    nonce = secrets.token_hex(16)
    return (int(code) + _mask(nonce)) % _CODE_SPACE, nonce


def unmask_code(masked: int, nonce: str) -> str:
    return f"{(masked - _mask(nonce)) % _CODE_SPACE:06d}"


_AUDIT_KEYS = _KeyPolicy(lambda: _audit_key(), lambda: None)


def _audit_key() -> str:
    key = str(settings.AUDIT_HASH_SECRET)
    if not key.strip():
        raise ImproperlyConfigured(_("AUDIT_HASH_SECRET must not be empty."))
    return key


def audit_email_fingerprint(email: str) -> str:
    return _sign(_AUDIT_KEYS.current(), f"audit_email:{_normalize_email(email)}")


def audit_session_fingerprint(session_key: str) -> str:
    return _sign(_AUDIT_KEYS.current(), f"audit_session:{session_key}")


class InvalidEncryptionTag(Exception):
    """Raised when authenticated AES-GCM decryption fails tag verification."""


def aesgcm_encrypt(key: bytes, nonce: bytes, plaintext: bytes, associated_data: bytes) -> bytes:
    """Encrypt and authenticate a block with AES-GCM from the single cryptographic point."""
    return AESGCM(key).encrypt(nonce, plaintext, associated_data)


def aesgcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes, associated_data: bytes) -> bytes:
    """Decrypt and verify a block with AES-GCM, raising InvalidEncryptionTag on failure."""
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, associated_data)
    except InvalidTag as exc:
        raise InvalidEncryptionTag("AES-GCM authentication failed.") from exc


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute hex SHA-256 integrity digest of a file from the single cryptographic point."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()
