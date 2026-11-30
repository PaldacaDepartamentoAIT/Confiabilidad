import base64
import binascii
import os
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, cast

from django.utils.text import format_lazy
from django.utils.translation import gettext_lazy as _

from apps.core.fingerprints import InvalidEncryptionTag, aesgcm_decrypt, aesgcm_encrypt

MAGIC = b"CONFBKP1"
KEY_BYTE_LENGTH = 32
NONCE_BYTE_LENGTH = 12
DEFAULT_CHUNK_SIZE = 4 * 1024 * 1024
MAX_KEY_ID_BYTES = 255


class BackupCryptoError(RuntimeError):
    """Raised when backup encryption keys or encrypted payloads are missing or invalid."""


def _parse_key_entry(raw_entry: str) -> tuple[str, bytes]:
    entry = raw_entry.strip()
    if ":" not in entry:
        raise BackupCryptoError(_("Backup encryption key must use <key_id>:<base64>."))
    key_id_raw, encoded_raw = entry.split(":", 1)
    key_id = key_id_raw.strip()
    encoded = encoded_raw.strip()
    if not key_id or len(key_id.encode("utf-8")) > MAX_KEY_ID_BYTES:
        raise BackupCryptoError(_("Backup encryption key_id is empty or too long."))
    if not encoded:
        raise BackupCryptoError(_("Backup encryption key material must not be empty."))
    try:
        raw_key = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BackupCryptoError(_("Backup encryption key must be valid base64.")) from exc
    if len(raw_key) != KEY_BYTE_LENGTH:
        raise BackupCryptoError(_("Backup encryption key must decode to 32 bytes."))
    return key_id, raw_key


@dataclass(frozen=True)
class BackupKeyRing:
    """Active encryption key plus optional historical decryption-only keys."""

    active_key_id: str
    keys: dict[str, bytes]

    @classmethod
    def from_config(
        cls,
        active_key: str,
        legacy_keys: list[str] | tuple[str, ...],
    ) -> "BackupKeyRing":
        if not str(active_key).strip():
            raise BackupCryptoError(_("Active backup encryption key is missing."))
        active_id, active_bytes = _parse_key_entry(str(active_key))
        keys: dict[str, bytes] = {active_id: active_bytes}
        for raw_legacy in legacy_keys:
            if not str(raw_legacy).strip():
                continue
            legacy_id, legacy_bytes = _parse_key_entry(str(raw_legacy))
            if legacy_id in keys:
                raise BackupCryptoError(
                    format_lazy(
                        _("Duplicate backup encryption key_id configured: {key_id}."),
                        key_id=legacy_id,
                    )
                )
            keys[legacy_id] = legacy_bytes
        return cls(active_key_id=active_id, keys=keys)

    @classmethod
    def from_settings(cls) -> "BackupKeyRing":
        from django.conf import settings

        return cls.from_config(
            active_key=str(settings.BACKUP_ENCRYPTION_ACTIVE_KEY),
            legacy_keys=[str(item) for item in settings.BACKUP_ENCRYPTION_LEGACY_KEYS],
        )

    def get_key(self, key_id: str) -> bytes:
        try:
            return self.keys[key_id]
        except KeyError as exc:
            raise BackupCryptoError(
                format_lazy(
                    _("Missing decryption key for backup key_id: {key_id}."),
                    key_id=key_id,
                )
            ) from exc


def _build_aad(key_id_bytes: bytes, chunk_index: int, is_final: bool) -> bytes:
    return MAGIC + key_id_bytes + struct.pack(">QB", chunk_index, 1 if is_final else 0)


def _read_header(stream: object) -> tuple[str, bytes, int]:
    fh = cast(BinaryIO, stream)
    magic = fh.read(len(MAGIC))
    if magic != MAGIC:
        raise BackupCryptoError(_("Invalid encrypted backup header magic."))
    key_id_len_raw = fh.read(2)
    if len(key_id_len_raw) != 2:
        raise BackupCryptoError(_("Truncated encrypted backup header."))
    (key_id_len,) = struct.unpack(">H", key_id_len_raw)
    if key_id_len == 0 or key_id_len > MAX_KEY_ID_BYTES:
        raise BackupCryptoError(_("Invalid key_id length in encrypted backup header."))
    key_id_bytes = fh.read(key_id_len)
    if len(key_id_bytes) != key_id_len:
        raise BackupCryptoError(_("Truncated key_id in encrypted backup header."))
    try:
        key_id = key_id_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise BackupCryptoError(_("Invalid UTF-8 key_id in backup header.")) from exc
    chunk_size_raw = fh.read(4)
    if len(chunk_size_raw) != 4:
        raise BackupCryptoError(_("Truncated chunk_size in encrypted backup header."))
    (chunk_size,) = struct.unpack(">I", chunk_size_raw)
    if chunk_size == 0:
        raise BackupCryptoError(_("Invalid zero chunk_size in encrypted backup header."))
    return key_id, key_id_bytes, chunk_size


def read_encrypted_key_id(encrypted_path: Path) -> str:
    """Inspect the encrypted backup header and return the key_id used to encrypt it."""
    with encrypted_path.open("rb") as fh:
        key_id, _, _ = _read_header(fh)
    return key_id


def encrypt_file(
    source_path: Path,
    dest_path: Path,
    key_ring: BackupKeyRing,
    *,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
) -> str:
    """Encrypt source_path into dest_path using authenticated chunked AES-256-GCM."""
    if chunk_size <= 0:
        raise BackupCryptoError(_("Encryption chunk_size must be positive."))

    key_id = key_ring.active_key_id
    key_id_bytes = key_id.encode("utf-8")
    key_bytes = key_ring.get_key(key_id)
    temp_path = dest_path.with_name(f".{dest_path.name}.{os.getpid()}.tmp")
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with source_path.open("rb") as src, temp_path.open("wb") as dst:
            dst.write(MAGIC)
            dst.write(struct.pack(">H", len(key_id_bytes)))
            dst.write(key_id_bytes)
            dst.write(struct.pack(">I", chunk_size))

            chunk_index = 0
            current = src.read(chunk_size)
            while True:
                nxt = src.read(chunk_size)
                is_final = len(nxt) == 0
                nonce = os.urandom(NONCE_BYTE_LENGTH)
                aad = _build_aad(key_id_bytes, chunk_index, is_final)
                ciphertext = aesgcm_encrypt(key_bytes, nonce, current, aad)
                dst.write(struct.pack(">I", len(ciphertext)))
                dst.write(nonce)
                dst.write(ciphertext)
                if is_final:
                    break
                current = nxt
                chunk_index += 1
        os.replace(temp_path, dest_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    return key_id


def decrypt_file(source_path: Path, dest_path: Path, key_ring: BackupKeyRing) -> str:
    """Decrypt source_path into dest_path after verifying every block's authentication tag."""
    temp_path = dest_path.with_name(f".{dest_path.name}.{os.getpid()}.tmp")
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        with source_path.open("rb") as src, temp_path.open("wb") as dst:
            key_id, key_id_bytes, chunk_size = _read_header(src)
            key_bytes = key_ring.get_key(key_id)
            max_ciphertext_len = chunk_size + 16
            chunk_index = 0
            saw_final = False

            while True:
                len_raw = src.read(4)
                if not len_raw:
                    break
                if len(len_raw) != 4:
                    raise BackupCryptoError(_("Truncated encrypted chunk length."))
                if saw_final:
                    raise BackupCryptoError(
                        _("Unexpected trailing data after final encrypted chunk.")
                    )
                (ct_len,) = struct.unpack(">I", len_raw)
                if ct_len < 16 or ct_len > max_ciphertext_len:
                    raise BackupCryptoError(_("Invalid encrypted chunk length."))

                nonce = src.read(NONCE_BYTE_LENGTH)
                if len(nonce) != NONCE_BYTE_LENGTH:
                    raise BackupCryptoError(_("Truncated encrypted chunk nonce."))
                ciphertext = src.read(ct_len)
                if len(ciphertext) != ct_len:
                    raise BackupCryptoError(_("Truncated encrypted chunk payload."))

                plaintext = _decrypt_chunk(
                    key_bytes=key_bytes,
                    nonce=nonce,
                    ciphertext=ciphertext,
                    key_id_bytes=key_id_bytes,
                    chunk_index=chunk_index,
                )
                if plaintext is None:
                    raise BackupCryptoError(_("Encrypted backup authentication failed."))
                chunk_plaintext, is_final = plaintext
                dst.write(chunk_plaintext)
                saw_final = is_final
                chunk_index += 1

            if not saw_final:
                raise BackupCryptoError(
                    _("Encrypted backup ended unexpectedly without final chunk.")
                )
        os.replace(temp_path, dest_path)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise

    return key_id


def _decrypt_chunk(
    *,
    key_bytes: bytes,
    nonce: bytes,
    ciphertext: bytes,
    key_id_bytes: bytes,
    chunk_index: int,
) -> tuple[bytes, bool] | None:
    for is_final in (False, True):
        aad = _build_aad(key_id_bytes, chunk_index, is_final)
        try:
            return aesgcm_decrypt(key_bytes, nonce, ciphertext, aad), is_final
        except InvalidEncryptionTag:
            continue
    return None
