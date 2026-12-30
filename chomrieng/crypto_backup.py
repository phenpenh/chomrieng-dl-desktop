from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path

_MAGIC = b"KHUNBAK1"
_ITERATIONS = 120_000
_KEY_LEN = 32
_SALT_LEN = 16
_NONCE_LEN = 16
_MAC_LEN = 32


def _derive_keys(passphrase: str, salt: bytes) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256",
        passphrase.encode("utf-8"),
        salt,
        _ITERATIONS,
        dklen=_KEY_LEN * 2,
    )
    return material[:_KEY_LEN], material[_KEY_LEN:]


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hashlib.sha256(enc_key + nonce + counter.to_bytes(8, "big")).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def encrypt_json_payload(payload: dict, passphrase: str) -> bytes:
    """Encrypt a JSON dict with PBKDF2-HMAC-SHA256 + SHA-256 CTR + HMAC-SHA256 (Encrypt-then-MAC)."""
    if not passphrase or len(passphrase) < 4:
        raise ValueError("Passphrase must be at least 4 characters.")
    plaintext = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    salt = os.urandom(_SALT_LEN)
    nonce = os.urandom(_NONCE_LEN)
    enc_key, mac_key = _derive_keys(passphrase, salt)
    stream = _keystream(enc_key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream))
    header = _MAGIC + salt + nonce
    tag = hmac.new(mac_key, header + ciphertext, hashlib.sha256).digest()
    return base64.b64encode(header + tag + ciphertext)


def decrypt_json_payload(blob: bytes, passphrase: str) -> dict:
    """Decrypt and authenticate a .khunbak backup blob."""
    if not passphrase:
        raise ValueError("Passphrase is required.")
    raw = base64.b64decode(blob.strip())
    min_len = len(_MAGIC) + _SALT_LEN + _NONCE_LEN + _MAC_LEN
    if len(raw) < min_len or not raw.startswith(_MAGIC):
        raise ValueError("Invalid encrypted backup format.")
    offset = len(_MAGIC)
    salt = raw[offset : offset + _SALT_LEN]
    offset += _SALT_LEN
    nonce = raw[offset : offset + _NONCE_LEN]
    offset += _NONCE_LEN
    tag = raw[offset : offset + _MAC_LEN]
    offset += _MAC_LEN
    ciphertext = raw[offset:]

    enc_key, mac_key = _derive_keys(passphrase, salt)
    header = _MAGIC + salt + nonce
    expected_tag = hmac.new(mac_key, header + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Wrong passphrase or backup file has been tampered with.")

    stream = _keystream(enc_key, nonce, len(ciphertext))
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream))
    data = json.loads(plaintext.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Decrypted backup is not a valid JSON object.")
    return data


def save_encrypted_backup(dest: Path, payload: dict, passphrase: str) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(encrypt_json_payload(payload, passphrase))
    return dest


def load_encrypted_backup(src: Path, passphrase: str) -> dict:
    return decrypt_json_payload(src.read_bytes(), passphrase)
