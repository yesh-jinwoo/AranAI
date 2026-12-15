"""Conservative Tamil and transliterated Tamil cues for sanitized intake.

Never translate stored statements. Return candidates only for unambiguous
assertions. Relative dates stay relative until timeline resolution.
"""

import re
import unicodedata

from app.agent.semantics import CONDITIONAL, FUTURE, NEGATIVE

UNCERTAIN = re.compile(
    r"\?|\b(?:if|no|maybe|might|perhaps|whether|theriyala|illa|illai|or|asked|quoted|demanded|sonnanga|ketanga|irundha|pochaa|pochu[an]a|approx)\b"
    r"|இல்ல|வில்லை|அல்ல|அல்லது|சுமார்|தெரிய|கேட்ட|சொன்னார்|என்றார்|என்றால்|எவ்வளவு|இழந்தேனா|போனதா"
)
DAY = {
    "yesterday": r"நேற்று|\b(?:nethu|netru|neththu)\b",
    "today": r"இன்று|இன்னைக்கு|\b(?:innaiku|innaikku|indru)\b",
}
TIME = {
    "morning": r"காலை|\bkaa?lai\b",
    "afternoon": r"மதியம்|\bmadh?iyam\b",
    "evening": r"மாலை|\bmaalai\b",
    "night": r"இரவு|ராத்திரி|\b(?:iravu|raathiri)\b",
}
PLATFORM = {
    "Google Pay": r"ஜி\s*பே|கூகுள் பே",
    "PhonePe": r"போன்\s*பே",
    "Paytm": r"பேடிஎம்",
    "Instagram": r"இன்ஸ்டாகிராம்",
    "WhatsApp": r"வாட்ஸ்\s*அப்",
    "Gmail": r"ஜிமெயில்",
    "Facebook": r"பேஸ்புக்",
}
# Match the whole amount, so a suffix of an identifier or a malformed
# thousands grouping cannot qualify as a loss.
VALUE = r"(?<![\w.,+/-])(?:₹|ரூ\.?|rs\.?|inr)?\s*(\d{1,3}(?:,\d{3})+|\d{1,7})(?:\.(\d{1,2}))?(?!\d|[.,]\d)"
RUPEES = r"(?:ரூபாய்|ரூபா|rupees|roo?bai|r[uo]{1,2}pa(?:i)?)"
LOSS = re.compile(
    VALUE
    + rf"\s*(?:{RUPEES}\s*)?(?:இழந்தேன்|போனது|pochu|izha(?:nt|nd|t)h?e+n)(?=$|[.! ,])"
)
PREFIX = re.compile(r"(?:இழந்தேன்|இழப்பு|பணம் போனது|panam pochu)\s+" + VALUE + r"[.! ]*$")
ANSWER = re.compile(VALUE + rf"\s*{RUPEES}[.! ]*")


def normalized(text):
    return unicodedata.normalize("NFC", text.casefold()).strip()


def uncertain(text):
    return any(p.search(text) for p in (CONDITIONAL, NEGATIVE, FUTURE, UNCERTAIN))


def amount(text, pending):
    s = normalized(text)
    if uncertain(s):
        return None
    if re.search(
        r"\b(?:code|number|id|otp|pin|ref|reference|usd|eur|gbp)\b|[$€£]|குறிப்பு எண்|கடவுச்சொல்",
        s,
    ):
        return None
    match = LOSS.search(s) or PREFIX.search(s)
    if not match and pending == "financialLoss":
        match = ANSWER.fullmatch(s)
    if not match or re.search(r"\d", s[: match.start()] + s[match.end() :]):
        return None
    return float(match[1].replace(",", "") + "." + (match[2] or "0"))


def details(text):
    s = normalized(text)
    if uncertain(s):
        return {}
    values = {}
    for field, aliases in (
        ("occurredAt", DAY),
        ("timeApprox", TIME),
        ("platform", PLATFORM),
    ):
        matches = [name for name, pattern in aliases.items() if re.search(pattern, s)]
        if len(matches) == 1:
            values[field] = matches[0]
    return values
