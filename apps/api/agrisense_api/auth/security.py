from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from enum import StrEnum

_PHONE_DIGITS = re.compile(r"\D+")


class MobileOperator(StrEnum):
    ROBI = "robi"
    AIRTEL = "airtel"


def normalize_bd_mobile(value: str) -> tuple[str, MobileOperator]:
    """Normalize and validate a Bangladesh Robi/Airtel mobile number."""
    digits = _PHONE_DIGITS.sub("", value)
    if digits.startswith("880"):
        digits = f"0{digits[3:]}"
    if len(digits) != 11 or not digits.startswith("01"):
        raise ValueError("Use an 11-digit Bangladesh Robi or Airtel mobile number.")
    prefix = digits[:3]
    if prefix == "018":
        operator = MobileOperator.ROBI
    elif prefix == "016":
        operator = MobileOperator.AIRTEL
    else:
        raise ValueError("Only Robi (018) and Airtel (016) numbers are supported.")
    return f"+880{digits[1:]}", operator


def hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=2**14,
        r=8,
        p=1,
        dklen=32,
    )
    return digest.hex(), salt.hex()


def verify_password(password: str, expected_hash: str, salt_hex: str) -> bool:
    actual_hash, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(actual_hash, expected_hash)


def issue_session_token() -> tuple[str, str]:
    token = secrets.token_urlsafe(32)
    return token, hash_session_token(token)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
