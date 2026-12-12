import re
from pydantic import ValidationInfo

_ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff]")

_PATTERNS = (
    re.compile(r"\b(?:(?:one[-\s]?time|verification|authentication|security|login|2fa|mfa)\s+"
               r"(?:verification\s+)?code|otp)\b\s*(?:(?:is|was)\s*)?[:=\-]?\s*"
               r"(?<!\d)\d(?:[ \-]?\d){3,7}(?!\d)", re.I),
    re.compile(r"\b(?:otp|one[-\s]?time password|upi pin|atm pin|transaction pin|pin|cvv)\b\s*(?:is|was|:|=|-)?\s*\d{3,8}\b", re.I),
    re.compile(r"\b(?:password|passcode)\b\s*(?:is|was|:|=|-)\s*(?!(?:hacked|stolen|reset|changed|compromised|leaked)\b)\S{3,}", re.I),
    re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)"),
    re.compile(r"\b(?:aadhaar|aadhar|account number|bank account|card number)\b\s*(?:is|was|:|=|-)?\s*\d{8,18}\b", re.I),
    # Tamil and Tanglish sensitive-value keywords
    re.compile(r"(?:ஓடிபி|ஓ\.டி\.பி|யுபிஐ\s*பின்|ஏடிஎம்\s*பின்|பின்\s*எண்)\s*(?:எண்|is|was|:|=|-)?\s*\d{3,8}\b", re.I),
    re.compile(r"(?:கடவுச்சொல்|பாஸ்வேர்ட்)\s*(?:is|was|:|=|-)\s*(?!(?:hacked|stolen|reset|changed|ஹேக்|மாற்ற|திருட)\S*)\S{3,}", re.I),
    re.compile(r"(?:வங்கி\s*கணக்கு|கணக்கு\s*எண்|கார்டு\s*எண்|ஆதார்\s*எண்?)\s*(?:எண்|is|was|:|=|-)?\s*\d[\d\s\-]{7,18}\d", re.I),
    re.compile(r"\b(?:en|ennoda|my)\s+(?:otp|pin|upi pin|atm pin|cvv)\b\s*(?:is|was|vanthu|:|=|-)?\s*\d{3,8}\b", re.I),
    re.compile(r"\b(?:en|ennoda)\s+(?:password|passcode)\b\s*(?:is|was|vanthu|:|=|-)\s*(?!(?:hacked|stolen|reset|changed|compromised|leaked|pochu|maranthu)\b)\S{3,}", re.I),
)


def strip_zero_width(value: str) -> str:
    return _ZERO_WIDTH_RE.sub("", value)


def reject_sensitive_text(value: str, _: ValidationInfo) -> str:
    normalized = strip_zero_width(value)
    if any(pattern.search(normalized) for pattern in _PATTERNS):
        raise ValueError("Remove passwords, OTPs, PINs, CVVs, or full financial-account details before sending.")
    return value
