import re
from pydantic import ValidationInfo

_PATTERNS = (
    re.compile(r"\b(?:(?:one[-\s]?time|verification|authentication|security|login|2fa|mfa)\s+"
               r"(?:verification\s+)?code|otp)\b\s*(?:(?:is|was)\s*)?[:=\-]?\s*"
               r"(?<!\d)\d(?:[ \-]?\d){3,7}(?!\d)", re.I),
    re.compile(r"\b(?:otp|one[-\s]?time password|upi pin|atm pin|transaction pin|pin|cvv)\b\s*(?:is|was|:|=|-)?\s*\d{3,8}\b", re.I),
    re.compile(r"\b(?:password|passcode)\b\s*(?:is|was|:|=|-)\s*(?!(?:hacked|stolen|reset|changed|compromised|leaked)\b)\S{3,}", re.I),
    re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
    re.compile(r"\b(?:aadhaar|aadhar|account number|bank account|card number)\b\s*(?:is|was|:|=|-)?\s*\d{8,18}\b", re.I),
)


def reject_sensitive_text(value: str, _: ValidationInfo) -> str:
    if any(pattern.search(value) for pattern in _PATTERNS):
        raise ValueError("Remove passwords, OTPs, PINs, CVVs, or full financial-account details before sending.")
    return value
