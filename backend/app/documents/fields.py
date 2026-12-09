"""Typed evidence proposals. Free-form document prose never leaves the worker."""

import re
from datetime import date
from decimal import Decimal
from app.agent.privacy import sanitize

PATTERNS = {
    "amount": r"(?:₹|\bINR\b|\bRs\.?)\s*([\d,]+(?:\.\d{1,2})?)(?![\d.])",
    "date": r"\b(20\d\d-\d\d-\d\d)\b",
    "time": r"\b((?:[01]?\d|2[0-3]):[0-5]\d(?:\s?[AP]M)?)\b",
    "domain": r"https?://(?:[A-Za-z0-9-]+\.)*([a-z][a-z0-9-]{0,30}\.(?:co\.in|org\.in|gov\.in|com|net|org|in|example))(?=[:/?#\s]|$)",
    "method": r"\b(UPI|IMPS|NEFT|RTGS)\b",
    "status": r"\b(successful|failed|pending|declined|reversed)\b",
    "reference": r"(?:reference|UTR|ref)\s*[:#]?\s*([*x]{3,}\d{4})\b",
    "platform": r"\b(Google Pay|PhonePe|Paytm|Gmail|Outlook|WhatsApp|Instagram|Facebook)\b",
    "indicator": r"\b(unrecognized login|new sign-in|password changed|suspicious link)\b",
}


def normalized(key, value):
    value = value.strip()
    if key == "amount":
        if (
            not re.fullmatch(r"\d{1,9}(?:\.\d{1,2})?", value)
            or not 0 < Decimal(value) <= 100_000_000
        ):
            raise ValueError("Invalid amount")
    elif key == "date":
        value = date.fromisoformat(value).isoformat()
    else:
        # Only allow values from the capture group, including edited values.
        if key in {"method", "status", "platform", "indicator"} and not re.fullmatch(
            PATTERNS[key], value, re.I
        ):
            raise ValueError("Invalid selection")
        if key == "domain" and not re.fullmatch(
            r"[a-z][a-z0-9-]{0,30}\[\.\](?:co\[\.\]in|org\[\.\]in|gov\[\.\]in|com|net|org|in|example)",
            value,
        ):
            raise ValueError("Use a defanged domain only")
        if key == "time" and not re.fullmatch(PATTERNS[key], value, re.I):
            raise ValueError("Invalid time")
        if key == "reference" and not re.fullmatch(r"[*x]{3,8}\d{4}", value, re.I):
            raise ValueError("Use a masked reference")
    return value


def proposals(text, page, method, confidence=None):
    clean, removed = sanitize(text)
    clean = clean.replace("\u200c", "").replace("\u200d", "")
    clean = re.sub(r"(\d+(?:\.\d{1,2})?)\s*ரூபாய்", r"INR \1", clean)
    fields = []
    for key, pattern in PATTERNS.items():
        for match in re.finditer(pattern, clean, re.I):
            value = match.group(1)
            if key == "domain":
                value = value.lower().replace(".", "[.]")
            if key == "amount":
                value = value.replace(",", "")
            try:
                value = normalized(key, value)
            except ValueError:
                continue
            fields.append(
                dict(
                    key=key,
                    value=value,
                    page=page,
                    method=method,
                    confidence=confidence,
                    confirmed=False,
                )
            )
            if len(fields) >= 24:
                return fields, removed
    return fields, removed
