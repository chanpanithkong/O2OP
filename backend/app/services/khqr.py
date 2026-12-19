"""Payment provider boundary (SRS 4.1).

Only a sandbox profile exists. A live ABA PayWay or Bakong profile needs the partner's contracted endpoints, signing
recipe and fixtures (SRS Appendix J gate "Payments"), so `get_provider()` refuses anything else rather than guessing.
"""
import base64
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import hmac
import json
from typing import Optional, Protocol
from sqlalchemy import select

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.core.exceptions import AppException
from app.models.money import Intent, SandboxTransfer
from app.services.pricing import money


@dataclass
class Inquiry:
    """The provider's own answer about one merchant reference."""

    status: str  # PAID | PENDING | NOT_FOUND
    transfer_ref: str = ""
    account_ref: str = ""
    merchant_ref: str = ""
    amount: Decimal = Decimal(0)
    currency: str = ""


class Provider(Protocol):
    name: str

    def qr(self, intent: Intent) -> str: ...
    def verify(self, body: bytes, signature: str) -> bool: ...
    async def inquire(self, merchant_ref: str) -> Inquiry: ...
    async def refund(self, payout_ref: str, transfer_ref: str, amount: Decimal, currency: str) -> str: ...


def _tlv(tag: str, value: str) -> str:
    return f"{tag}{len(value.encode()):02d}{value}"


def _crc16(data: str) -> str:
    crc = 0xFFFF
    for byte in data.encode():
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return f"{crc:04X}"


def emv_payload(intent: Intent) -> str:
    """EMV-style dynamic QR with a fixed amount (FR-089). Sandbox payee, so no real bank will settle it."""
    body = (
        _tlv("00", "01") + _tlv("01", "12") + _tlv("29", _tlv("00", intent.receiver_ref)) + _tlv("52", "5999")
        + _tlv("53", {"KHR": "116", "USD": "840"}[intent.currency]) + _tlv("54", f"{money(intent.amount, intent.currency):f}") + _tlv("58", "KH")
        + _tlv("59", intent.payee_name[:25]) + _tlv("60", "Phnom Penh") + _tlv("62", _tlv("01", intent.merchant_ref[:25])) + "6304"
    )
    return body + _crc16(body)


class Sandbox:
    name = "sandbox"

    def qr(self, intent: Intent) -> str:
        return emv_payload(intent)

    @staticmethod
    def sign(body: bytes) -> str:
        return base64.b64encode(hmac.new(get_settings().PAYMENT_CALLBACK_KEY.encode(), body, hashlib.sha512).digest()).decode()

    def verify(self, body: bytes, signature: str) -> bool:
        return hmac.compare_digest(self.sign(body).encode(), (signature or "").encode())

    async def inquire(self, merchant_ref: str) -> Inquiry:
        async with AsyncSessionLocal() as db:
            rows = (
                await db.execute(select(SandboxTransfer).where(SandboxTransfer.merchant_ref == merchant_ref).order_by(SandboxTransfer.created_at.desc()))
            ).scalars().all()
        if not rows:
            return Inquiry("NOT_FOUND")
        r = rows[0]
        return Inquiry(r.status, r.transfer_ref, r.account_ref, r.merchant_ref, r.amount, r.currency)

    async def refund(self, payout_ref: str, transfer_ref: str, amount: Decimal, currency: str) -> str:
        return f"SBX-{payout_ref}"


def callback_body(event_ref: str, account_ref: str, merchant_ref: str, status: str = "PAID") -> bytes:
    return json.dumps({"event_ref": event_ref, "account_ref": account_ref, "merchant_ref": merchant_ref, "status": status}, separators=(",", ":")).encode()


def get_provider(name: Optional[str] = None) -> Provider:
    name = name or get_settings().PAYMENT_PROVIDER
    if name != "sandbox":
        raise AppException(503, "DEPENDENCY_UNAVAILABLE", f"Payment profile '{name}' is not installed", "សេវាទូទាត់មិនទាន់រួចរាល់")
    return Sandbox()
