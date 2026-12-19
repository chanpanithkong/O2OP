"""Hashing, encryption at rest and short-lived signed links."""
import base64
import hashlib
import hmac
import json
import secrets
from cryptography.fernet import Fernet

from app.core.config import get_settings
from app.services import clock


def _key() -> bytes:
    s = get_settings()
    return (s.DATA_KEY or s.JWT_SECRET_KEY).encode()


def digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def keyed(*parts: str) -> str:
    """Keyed hash for low-entropy values (phones, one-time codes): useless without the server key."""
    return hmac.new(_key(), "\x1f".join(parts).encode(), hashlib.sha256).hexdigest()


def same(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())


def _fernet() -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"at-rest" + _key()).digest()))


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    return _fernet().decrypt(value.encode()).decode()


def token() -> str:
    return secrets.token_urlsafe(32)


def otp_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def pickup_code(order_id: str) -> str:
    """Recomputed for the order owner, so only its hash is stored."""
    return f"{int(keyed('pickup', order_id)[:12], 16) % 1_000_000:06d}"


def sign_grant(kind: str, ref: str, subject: str, ttl: int) -> str:
    body = json.dumps({"k": kind, "r": ref, "s": subject, "e": int(clock.now().timestamp()) + ttl}, separators=(",", ":"))
    raw = base64.urlsafe_b64encode(body.encode()).decode().rstrip("=")
    return f"{raw}.{keyed('grant', raw)}"


def open_grant(value: str, kind: str) -> dict | None:
    raw, _, sig = value.partition(".")
    if not sig or not same(sig, keyed("grant", raw)):
        return None
    data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    if data["k"] != kind or data["e"] <= clock.now().timestamp():
        return None
    return data
