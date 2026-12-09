import math
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from django.utils import timezone

from apps.accounts import codes, conf
from apps.accounts.models import CodeProcess
from apps.core import fingerprints

ISSUED_FIELDS = [
    "public_id",
    "code_hash",
    "code_expires_at",
    "failed_attempts",
    "code_validated_at",
    "resend_count",
    "last_sent_at",
]


class VerifyResult(StrEnum):
    VERIFIED = "verified"
    WRONG_CODE = "wrong_code"
    LOCKED = "locked"
    CODE_EXPIRED = "code_expired"
    EXPIRED = "expired"
    ALREADY_VERIFIED = "already_verified"
    NOT_FOUND = "not_found"


@dataclass(frozen=True)
class ProcessStatus:
    code_expires_in: int
    resend_in: int
    resends_left: int
    locked: bool
    expired: bool


class FlowResendRefusal(StrEnum):
    NOT_FOUND = "not_found"
    EXPIRED = "expired"
    UNAVAILABLE = "resend_unavailable"


@dataclass(frozen=True)
class PasswordRejected:
    codes: tuple[str, ...]


def read_status(process: CodeProcess, *, expired: bool) -> ProcessStatus:
    now = timezone.now()
    resend_at = (
        now if process.last_sent_at is None else process.last_sent_at + conf.resend_interval()
    )
    return ProcessStatus(
        code_expires_in=_seconds_until(process.code_expires_at, now),
        resend_in=_seconds_until(resend_at, now),
        resends_left=max(0, conf.max_resends() - process.resend_count),
        locked=process.is_locked,
        expired=expired,
    )


def _seconds_until(moment: datetime, now: datetime) -> int:
    return max(0, math.ceil((moment - now).total_seconds()))


def can_flow_resend(process: CodeProcess, *, now: datetime) -> bool:
    waiting = (
        process.last_sent_at is not None and now < process.last_sent_at + conf.resend_interval()
    )
    return (
        not waiting
        and process.resend_count < conf.max_resends()
        and process.code_validated_at is None
    )


def verify_flow_code(process: CodeProcess, purpose: codes.Purpose, code: str) -> VerifyResult:
    # Comparar antes de mirar code_validated_at evita distinguir plaza y proceso real (RF-017).
    if process.is_locked:
        return VerifyResult.LOCKED
    matches = fingerprints.code_matches(purpose, process.public_id, code, process.code_hash)
    if matches and process.code_validated_at is not None:
        return VerifyResult.VERIFIED
    if timezone.now() >= process.code_expires_at:
        return VerifyResult.CODE_EXPIRED
    if not matches:
        process.failed_attempts += 1
        process.save(update_fields=["failed_attempts"])
        return VerifyResult.WRONG_CODE
    process.code_validated_at = timezone.now()
    process.save(update_fields=["code_validated_at"])
    return VerifyResult.VERIFIED


def issue_code(process: CodeProcess, purpose: codes.Purpose, public_id: str | None = None) -> str:
    process.public_id = public_id or codes.generate_public_id()
    process.failed_attempts = 0
    process.code_validated_at = None
    process.resend_count = 0
    process.last_sent_at = timezone.now()
    return _set_new_code(process, purpose)


def renew_code(process: CodeProcess, purpose: codes.Purpose, *, keep_deadline: bool = False) -> str:
    # Con keep_deadline se conserva el plazo que fijó el reenvío aceptado (D-19 de registro-flujo).
    deadline = process.code_expires_at
    process.failed_attempts = 0
    code = _set_new_code(process, purpose)
    if keep_deadline:
        process.code_expires_at = deadline
    process.save(update_fields=["code_hash", "code_expires_at", "failed_attempts"])
    return code


def check_code(process: CodeProcess, purpose: codes.Purpose, code: str) -> VerifyResult:
    if process.code_validated_at is not None:
        return VerifyResult.ALREADY_VERIFIED
    if process.is_locked:
        return VerifyResult.LOCKED
    if timezone.now() >= process.code_expires_at:
        return VerifyResult.CODE_EXPIRED
    if not fingerprints.code_matches(purpose, process.public_id, code, process.code_hash):
        process.failed_attempts += 1
        process.save(update_fields=["failed_attempts"])
        return VerifyResult.WRONG_CODE
    process.code_validated_at = timezone.now()
    process.save(update_fields=["code_validated_at"])
    return VerifyResult.VERIFIED


def _set_new_code(process: CodeProcess, purpose: codes.Purpose) -> str:
    code = codes.generate_code()
    process.code_hash = fingerprints.code_fingerprint(purpose, process.public_id, code)
    process.code_expires_at = timezone.now() + conf.code_ttl()
    return code
