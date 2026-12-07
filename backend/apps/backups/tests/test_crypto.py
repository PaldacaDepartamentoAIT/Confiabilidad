import base64
from pathlib import Path

import pytest

from apps.backups.crypto import (
    BackupCryptoError,
    BackupKeyRing,
    decrypt_file,
    encrypt_file,
    read_encrypted_key_id,
)


def _key(key_id: str, byte_val: int) -> str:
    raw = bytes([byte_val]) * 32
    return f"{key_id}:{base64.b64encode(raw).decode('ascii')}"


def test_encrypt_and_decrypt_multi_chunk_roundtrip_and_key_rotation(tmp_path: Path) -> None:
    ring_v1 = BackupKeyRing.from_config(active_key=_key("k1", 1), legacy_keys=[])
    plaintext = b"postgres-dump-payload-" * 20
    src = tmp_path / "dump.bin"
    enc = tmp_path / "dump.bin.enc"
    src.write_bytes(plaintext)

    used_key_id = encrypt_file(src, enc, ring_v1, chunk_size=64)
    assert used_key_id == "k1"
    assert enc.read_bytes() != plaintext
    assert b"postgres-dump-payload" not in enc.read_bytes()
    assert read_encrypted_key_id(enc) == "k1"

    # Tras rotar a k2, k1 pasa a legacy_keys y debe seguir descifrando sin re-cifrar.
    ring_v2 = BackupKeyRing.from_config(active_key=_key("k2", 2), legacy_keys=[_key("k1", 1)])
    restored = tmp_path / "restored.bin"
    dec_key_id = decrypt_file(enc, restored, ring_v2)
    assert dec_key_id == "k1"
    assert restored.read_bytes() == plaintext


def test_encrypt_handles_empty_file_and_aborts_on_missing_or_invalid_key(tmp_path: Path) -> None:
    src = tmp_path / "empty.bin"
    src.write_bytes(b"")
    enc = tmp_path / "empty.bin.enc"
    ring = BackupKeyRing.from_config(active_key=_key("k1", 3), legacy_keys=[])

    encrypt_file(src, enc, ring, chunk_size=64)
    out = tmp_path / "empty_out.bin"
    decrypt_file(enc, out, ring)
    assert out.read_bytes() == b""

    with pytest.raises(BackupCryptoError):
        BackupKeyRing.from_config(active_key="", legacy_keys=[])

    with pytest.raises(BackupCryptoError):
        BackupKeyRing.from_config(active_key="k1:not-base64", legacy_keys=[])

    wrong_ring = BackupKeyRing.from_config(active_key=_key("k2", 9), legacy_keys=[])
    missing_out = tmp_path / "missing_key_out.bin"
    with pytest.raises(BackupCryptoError):
        decrypt_file(enc, missing_out, wrong_ring)
    assert not missing_out.exists()

    with pytest.raises(BackupCryptoError):
        BackupKeyRing.from_config(active_key=_key("k1", 1), legacy_keys=[_key("k1", 2)])

    short_key = f"k1:{base64.b64encode(b'short').decode('ascii')}"
    with pytest.raises(BackupCryptoError):
        BackupKeyRing.from_config(active_key=short_key, legacy_keys=[])

    bad_magic = tmp_path / "bad_magic.enc"
    bad_magic.write_bytes(b"NOTVALID")
    with pytest.raises(BackupCryptoError):
        decrypt_file(bad_magic, tmp_path / "bad_magic_out.bin", ring)


def test_decrypt_aborts_and_leaves_no_partial_file_on_tampering_or_truncation(
    tmp_path: Path,
) -> None:
    ring = BackupKeyRing.from_config(active_key=_key("k1", 5), legacy_keys=[])
    src = tmp_path / "data.bin"
    src.write_bytes(b"A" * 200)
    enc = tmp_path / "data.bin.enc"
    encrypt_file(src, enc, ring, chunk_size=64)

    # Alterar un byte del texto cifrado.
    tampered = tmp_path / "tampered.enc"
    raw = bytearray(enc.read_bytes())
    raw[-10] ^= 0xFF
    tampered.write_bytes(bytes(raw))
    tampered_out = tmp_path / "tampered_out.bin"
    with pytest.raises(BackupCryptoError):
        decrypt_file(tampered, tampered_out, ring)
    assert not tampered_out.exists()
    assert list(tmp_path.glob("*.tmp")) == []

    # Truncar justo en límite de bloque eliminando el último bloque completo.
    header_end = 8 + 2 + len("k1") + 4
    first_ct_len = int.from_bytes(enc.read_bytes()[header_end : header_end + 4], "big")
    first_chunk_end = header_end + 4 + 12 + first_ct_len
    boundary_truncated = tmp_path / "boundary_truncated.enc"
    boundary_truncated.write_bytes(enc.read_bytes()[:first_chunk_end])
    boundary_out = tmp_path / "boundary_out.bin"
    with pytest.raises(BackupCryptoError):
        decrypt_file(boundary_truncated, boundary_out, ring)
    assert not boundary_out.exists()

    # Truncar a mitad de un bloque.
    truncated = tmp_path / "truncated.enc"
    truncated.write_bytes(enc.read_bytes()[:-20])
    truncated_out = tmp_path / "truncated_out.bin"
    with pytest.raises(BackupCryptoError):
        decrypt_file(truncated, truncated_out, ring)
    assert not truncated_out.exists()
