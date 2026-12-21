"""Parse a single scaled INR expression without rewriting the stored message."""

import re
from decimal import Decimal

THOUSAND = {"k", "thousand", "aayiram", "ayiram", "ஆயிரம்"}
LAKH = {"lac", "lacs", "lakh", "lakhs", "latcham", "laksham", "லட்சம்", "இலட்சம்"}
UNITS = "|".join(sorted(THOUSAND | LAKH, key=len, reverse=True))
# Even unsupported or malformed scales must never reach the prefix-only parser.
SCALE = re.compile(
    # Tamil units can end in a combining mark, so a word boundary is unsafe.
    rf"\d(?:k|\s*(?:{UNITS}|millions?|crores?|billions?|kg|km|kilo)(?![a-z]))",
    re.IGNORECASE,
)
TOKEN = re.compile(
    rf"(?<![\w.,/+\-])(?:(?:₹|rs\.?|inr|ரூ\.?)\s*)?"
    rf"([0-9]{{1,6}}(?:\.[0-9]{{1,2}})?)\s*({UNITS})(?=\s|[.! ,]|$)"
    r"(?:\s+(?:rupees|inr|ரூபாய்|ரூபா|roobai))?(?=\s|[.! ,]|$)",
    re.IGNORECASE,
)
UNSAFE = re.compile(
    r"[$€£?%]|\b(?:usd|eur|gbp|dollars?|followers?|views?|likes?|points?|subscribers?|"
    r"maybe|or|no|not|never|if|about|around|approx|approximately|almost|asked|requested|would|might|could|possibly|roughly|guess|less|more|"
    r"quoted|demanded|said|told|claims?|theriyala|illa|illai|ketanga|sonnanga)\b"
    r"|இல்ல|வில்லை|சுமார்|அல்லது|கேட்ட|தெரிய|என்றால்",
    re.IGNORECASE,
)


def expand(text):
    """Return original, expanded or None (unsafe). Call only on sanitized text."""
    if not SCALE.search(text):
        return text
    m = TOKEN.search(text)
    if not m or UNSAFE.search(text):
        return None
    before, after = text[: m.start()], text[m.end() :]
    if re.search(r"\d", before + after):
        return None
    # Unknown trailing units (tokens, points, etc.) are not rupee amounts.
    if not re.match(
        r"^(?:[.,! ]*$|\s+(?:(?:in|on|to|from|through|via|yesterday|today|was|instead|pochu|izhandhen)\b|இழந்தேன்|போனது))",
        after,
        re.IGNORECASE,
    ):
        return None
    factor = 1000 if m[2].casefold() in THOUSAND else 100000
    value = int(Decimal(m[1]) * factor)
    if not 0 < value <= 100_000_000:
        return None
    return before + "₹" + str(value) + after
