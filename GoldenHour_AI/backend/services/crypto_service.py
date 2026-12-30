"""Field-level authenticated encryption (Fernet AES-128-CBC + HMAC-SHA256) for PII fields.

Protects sensitive contact strings (callback_number, verified_contact) at rest
using the established `cryptography` library. Never invents custom crypto.
"""

from __future__ import annotations

import base64
import hashlib
import os

from cryptography.fernet import Fernet, InvalidToken


def _get_fernet() -> Fernet:
    env_key = os.getenv("GOLDENHOUR_ENC_KEY", "").strip()
    if env_key:
        return Fernet(env_key.encode("utf-8"))
    secret = os.getenv("GOLDENHOUR_SECRET", "goldenhour-hyderabad-test-secret-change-in-prod").encode("utf-8")
    derived = base64.urlsafe_b64encode(hashlib.sha256(secret).digest())
    return Fernet(derived)


def encrypt_pii(plaintext: str | None) -> str | None:
    if not plaintext:
        return plaintext
    if plaintext.startswith("enc:"):
        return plaintext
    token = _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")
    return f"enc:{token}"


def decrypt_pii(ciphertext: str | None) -> str | None:
    if not ciphertext:
        return ciphertext
    if not ciphertext.startswith("enc:"):
        return ciphertext
    try:
        raw = ciphertext[4:].encode("ascii")
        return _get_fernet().decrypt(raw).decode("utf-8")
    except (InvalidToken, ValueError):
        return "[encrypted]"
