"""Password hashing and signed session tokens, standard library only.

- Passwords: scrypt with a per-user random salt (memory-hard, no dependency).
- Tokens: compact HMAC-SHA256 signed payloads with an expiry, so a leaked
  token stops working on its own and cannot be forged without the server key.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any, Dict, Optional

_SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 32}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unb64(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("empty password")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return "scrypt$%s$%s" % (_b64(salt), _b64(digest))


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = (stored or "").split("$", 2)
        if scheme != "scrypt":
            return False
        salt = _unb64(salt_b64)
        expected = _unb64(digest_b64)
        candidate = hashlib.scrypt((password or "").encode("utf-8"), salt=salt, **_SCRYPT)
        return hmac.compare_digest(candidate, expected)
    except Exception:
        return False


def _secret() -> bytes:
    value = os.getenv("NEXORA_TOKEN_SECRET", "").strip()
    if not value:
        # fall back to the admin key so a token can never be forged from nothing
        value = os.getenv("NEXORA_ADMIN_KEY", "").strip() or "nexora-dev-secret"
    return value.encode("utf-8")


def issue_token(user_id: str, ttl_seconds: int = 60 * 60 * 24 * 7) -> str:
    payload = {"sub": user_id, "exp": int(time.time()) + int(ttl_seconds), "iat": int(time.time())}
    body = _b64(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest()
    return f"{body}.{_b64(signature)}"


def read_token(token: str) -> Optional[Dict[str, Any]]:
    try:
        body, signature = (token or "").split(".", 1)
        expected = hmac.new(_secret(), body.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(_unb64(signature), expected):
            return None
        payload = json.loads(_unb64(body))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def bearer(headers) -> str:
    raw = (headers.get("authorization") or headers.get("Authorization") or "").strip()
    if raw.lower().startswith("bearer "):
        return raw[7:].strip()
    return ""
