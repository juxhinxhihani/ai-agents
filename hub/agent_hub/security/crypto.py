"""Token generation, hashing, signed values and Fernet encryption."""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from cryptography.fernet import Fernet, InvalidToken

ACCESS_PREFIX = "ah_at_"
REFRESH_PREFIX = "ah_rt_"
PAT_PREFIX = "ah_pat_"
DEVICE_PREFIX = "ah_dc_"
CODE_PREFIX = "ah_ac_"


def new_token(prefix: str = "") -> str:
    """256-bit random token, URL-safe, with a visible prefix."""
    return prefix + secrets.token_urlsafe(32)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


class Signer:
    """HMAC-SHA256 signed, expiring JSON values (cookies, CSRF tokens)."""

    def __init__(self, secret: str, purpose: str) -> None:
        self._key = hashlib.sha256(f"{purpose}:{secret}".encode()).digest()

    def _mac(self, payload: str) -> str:
        return _b64(hmac.new(self._key, payload.encode(), hashlib.sha256).digest())

    def sign(self, value: dict[str, Any], ttl_seconds: int) -> str:
        payload = _b64(json.dumps({"v": value, "exp": int(time.time()) + ttl_seconds}, separators=(",", ":")).encode())
        return f"{payload}.{self._mac(payload)}"

    def unsign(self, token: str) -> dict[str, Any] | None:
        try:
            payload, mac = token.rsplit(".", 1)
        except ValueError:
            return None
        if not hmac.compare_digest(mac, self._mac(payload)):
            return None
        try:
            data = json.loads(_unb64(payload))
        except ValueError:
            return None
        if not isinstance(data, dict) or data.get("exp", 0) < time.time():
            return None
        value = data.get("v")
        return value if isinstance(value, dict) else None

    def mac(self, value: str) -> str:
        """Deterministic MAC of a value (used for per-session CSRF tokens)."""
        return self._mac(value)


class TokenCipher:
    """Fernet encryption for stored third-party tokens (GitHub)."""

    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode()) if key else None

    def encrypt(self, value: str) -> str:
        if self._fernet is None:
            raise RuntimeError("FERNET_KEY is not configured")
        return self._fernet.encrypt(value.encode()).decode()

    def decrypt(self, value: str) -> str | None:
        if self._fernet is None:
            return None
        try:
            return self._fernet.decrypt(value.encode()).decode()
        except InvalidToken:
            return None
