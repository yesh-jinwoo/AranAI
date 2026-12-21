"""Calculate a review-only INR total from explicitly separate reported losses."""

import re
from dataclasses import dataclass
from decimal import Decimal

from app.agent import scaled_money
from app.agent.contracts import AnswerStatus

# Parse the whole statement. Never sum arbitrary numbers in a chat or receipt.
AMOUNT = re.compile(
    rf"(?:(?:₹|rs\.?|inr|ரூ\.?)\s*)?(?:[0-9]{{1,3}}(?:,[0-9]{{3}})+|[0-9]{{1,8}})"
    rf"(?:\.[0-9]{{1,2}})?(?:\s*(?:{scaled_money.UNITS}))?(?:\s*(?:rupees|ரூபாய்|roobai))?"
)
SEQUENCE = re.compile(
    r"(?:first )?i lost #(?:(?:,? (?:and (?:then )?|plus |then |later )|, )(?:i lost )?(?:another )?#)+"
    r"(?: in (?:a |an )?(?:upi |online |investment |payment )?(?:scam|fraud))?"
    r"|(?:naan )?# (?:pochu|izhandhen)(?:(?:, ?| )(?:(?:apram|appuram|aprom|innum) )?# (?:pochu|izhandhen))+"
    r"|(?:நான் )?# இழந்தேன்(?:(?:, ?| )(?:(?:பிறகு|மேலும்|பின்னர்) )?# இழந்தேன்)+"
)
EXTRA = re.compile(
    r"i lost (?:another|an additional) #|innum # (?:pochu|izhandhen)|மேலும் # இழந்தேன்"
)


@dataclass(frozen=True)
class Review:
    parts: tuple[Decimal, ...]
    additional: bool

    def prompt(self, lang):
        if not self.parts:
            return {
                "ta": "இழப்பை மாற்றவில்லை. மொத்த இழப்பை ரூபாயில் தனியாகச் சொல்லுங்கள்.",
                "ta-Latn": "Loss-ai maathala. Motha izhappai rupees-la thaniya sollunga.",
            }.get(
                lang,
                "I left the loss unchanged. Please tell me the total loss in rupees separately.",
            )
        total = sum(self.parts)
        expression = " + ".join(f"{v:.2f}" for v in self.parts)
        result = f"INR {expression} = **INR {total:.2f}**"
        return {
            "ta": f"இவை தனித்தனி இழப்புகள் என்றால் {result}. பதிவை மாற்றவில்லை. இதுவே மொத்த இழப்பு என்றால் “சரியான இழப்பு INR {total:.2f}” என்று சொல்லுங்கள்.",
            "ta-Latn": f"Idhellam thani thani loss-na {result}. Record-ai maathala. Idhu dhaan motha loss-na “Sariyana izhappu INR {total:.2f}” nu sollunga.",
        }.get(
            lang,
            f"If these are separate losses, {result}. I haven’t changed the recorded loss. If this is your full loss, say “My total loss was INR {total:.2f}”.",
        )


def is_sequence(text):
    template = AMOUNT.sub("#", text.strip().casefold().rstrip(".!"))
    return bool(SEQUENCE.fullmatch(template) or EXTRA.fullmatch(template))


def calculate(raw, ctx):
    if not any(c.isdigit() for c in raw) or "#" in raw:
        return None
    text = raw.removesuffix(".").removesuffix("!")
    matches = list(AMOUNT.finditer(text))
    if not 1 <= len(matches) <= 6:
        return None
    template = AMOUNT.sub("#", text)
    extra = bool(EXTRA.fullmatch(template))
    if not extra and not SEQUENCE.fullmatch(template):
        return None
    parts = []
    if extra:
        fact = ctx.facts.get("financialLoss")
        if (
            not fact
            or fact.status != AnswerStatus.PROVIDED
            or not isinstance(fact.value, dict)
            or fact.value.get("currency") != "INR"
        ):
            return Review((), True)
        previous = fact.value.get("amount")
        if type(previous) not in (float, int) or previous <= 0:
            return Review((), True)
        parts.append(Decimal(str(previous)))
    for match in matches:
        expanded = scaled_money.expand(match[0].strip())
        if not expanded:
            return Review((), extra)
        value = Decimal(re.search(r"[0-9]+(?:\.[0-9]+)?", expanded.replace(",", ""))[0])
        if value <= 0:
            return Review((), extra)
        parts.append(value)
    if sum(parts) > 100_000_000 or any(v != v.quantize(Decimal("0.01")) for v in parts):
        return Review((), extra)
    return Review(tuple(parts), extra)


CALLBACK = re.compile(
    r"(?:yes|ok(?:ay)?|ஆமாம்|ஆம்|aama|(?:what(?:'s| is) (?:the |my )?)?(?:total|sum)(?: loss| amount)?(?: again)?|"
    r"how much (?:altogether|in total)|(?:total|motham) evlo|மொத்தம் எவ்வளவு)[?!. ]*",
    re.IGNORECASE,
)
