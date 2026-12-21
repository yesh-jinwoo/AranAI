"""Read-only grammatical signals. Never translate or rewrite a stored statement."""

import re
from dataclasses import dataclass

from app.agent import scaled_money

CONDITIONAL = re.compile(
    r"^(?:what (?:would |will |could )?(?:happen(?:s)? )?if|suppos|imagine|hypothetical|in theory|if (?:i|someone|my|a |the |we|they)|my friend wants to understand|ஒருவேளை)"
    r"|(?:ினால்|த்தால்|ட்டால்|ந்தால்|ன்றால்|ட்டால்|போனால்|விட்டால்|என்றால்|ஆச்சுனா)"
    r"|\b(?:panninaa?|pannaa|aachunaa?|aanaa?|poitaa?|ponaa|maathinaa?|irundhaa?) (?:enna|epdi|what)|\bpannina\b|\baachuna\b"
)
ACTION = re.compile(
    r"\b(?:chang|reset|updat|block|contact|call|phon|fil(?:e|ing)|report|recover|delet|sign(?:ed)? out|log(?:ged)? out|logout|log out|submit|notif|remov|uninstall|lock|inform(?!ation)|alert|reach|maath|maat|pes|thaduth|meett|neekk|pugaar)\w*"
    r"|மாற்ற|மாற்றி|அளி|தடு|தடுத்|தொடர்பு|நீக்க|மீட்|வெளியேற|புகார்|அழை|பேசி|சமர்ப்பி|அறிவி|பதிவு|செய்த|முடக்|அழித்"
)
RESOURCE = re.compile(
    r"password|passcode|card|account|bank|police|complaint|message|profile|session|app\b|device|computer|laptop|browser|login|கடவுச்சொ|வங்கி|கணக்க|கணக்|புகார்|செயலி|அட்டை|காவல்|கணினி|சாதன|சேமி|இருப்பிட|மீட்க|மின்னஞ்ச|செய்தி"
)
NEGATIVE = re.compile(
    r"n't|\b(?:not|never|yet to|still to|illai|illa|pan+ala|pan+la|seiyala|maathala|pesala|podala|mudiyala)\b|வில்லை|இல்லை|செய்யல|(?:மாற்ற|அழைக்க|பண்ண|தடுக்க|பேச|கொடுக்க|நீக்க)ல(?:\s|$)"
)
ADVICE = re.compile(
    r"\b(?:should|must|ought|advisable|necessary|would i need|do i need|do i have to|have to|need to|recommended|supposed to|worth|better to)\b|வேண்டுமா|வேண்டும்|லாமா|வேணுமா|(?:anuma|anumaa|alama|alaama|anum|venuma|venum|numa)\b"
)
FUTURE = re.compile(
    r"\b(?:might|may|could|will|would|shall|plan|planning|intend|thinking|maybe|unsure|going to|want to|about to|tomorrow|pannalam|pannalaam|pannuven|poren)\b|கிறேன்|கின்றேன்|நினைக்க|ப்போகிற|வேன்|லாம்|நாளை"
)
PAST = re.compile(
    r"\b(?:changed|blocked|contacted|called|filed|reported|recovered|deleted|signed out|logged out|submitted|notified|informed|removed|uninstalled|phoned|alerted|updated|reached|spoke|froze|reset)\b|(?:itt?en|itt?een|in[e]+n|pann[e]+n|chuten|achen|panniyachu)\b|(?:ேன்|விட்டது|செய்தாச்சு|முடிந்தது)"
)
FIRST_PERSON = re.compile(
    r"^(?:i\b|i've\b|we\b|naan\b|nan\b|நான்|நாங்கள்)|ேன்|(?:itt?en|itt?een|inen|pann[e]+n)\b"
)
CHANGE = re.compile(
    r"\b(?:amend|revise|change|fix|correct|update|adjust|replace|make|actually|instead|meant|sorry|oops|rather|correction|ma+th+\w*|mathu\w*|thiruth\w*|sariyana)\b|மாற்ற|திருத்த|சரியான|உண்மையான|பதிலாக|தவறாக|சரி செய்"
)
LOSS = re.compile(r"\b(?:loss|izhappu|nashtam|nash[t]?am)\b|இழப்|நஷ்ட")
AMOUNT = re.compile(
    r"\b(?:amount|figure|sum|debit|total|thogai|thokai|panam|value)\b|தொகை|தொகைய|பணம்"
)
TRANSACTION = re.compile(
    r"\b(?:transaction|transfer|receipt|reference|evidence|invoice|payment id|utr|txn)\b|பரிவர்த்தனை|ரசீது|ஆதார"
)
NUMBER = re.compile(r"(?<![\d.,])\d+(?:,\d{3})*(?:\.\d{1,2})?(?!\d|[.,]\d)")


def action_status(s):
    """Classify modality before tense. An advice question can contain past verbs."""
    if re.search(
        r"[.!;]\s+(?:where|how|what|which|can i|should i|enga|epdi|எங்க|எப்பட|புகார்|என்ன)",
        s,
    ):
        return None
    s = s.replace("’", "'").casefold()
    if CONDITIONAL.search(s) or not ACTION.search(s):
        return None
    if re.search(r"\b(?:draft|my report|the report|report pdf)\b|அறிக்கை|வரைவ", s):
        return None
    if re.search(
        r"\b(?:file|submit|lodge|register|track|podanum)\b.*complaint|complaint.*(?:epdi|podanum)|புகார்.*(?:எப்படி|எங்கே|என்ன)",
        s,
    ) and not NEGATIVE.search(s):
        return None
    if re.search(
        r"\b(?:whether|forgot|unsure|not sure|don't remember|can't remember|can't recall|uncertain|not certain|might have|possibly|theriyala)\b|தெரியவில்லை|நினைவில்லை",
        s,
    ):
        return "uncertain"
    if (
        NEGATIVE.search(s)
        and not re.search(r"\?|எப்படி|epdi|should", s)
        and (RESOURCE.search(s) or re.match(r"i |நான்|naan ", s))
    ):
        return "negated"
    if re.search(
        r"\b(?:how|when|where|what|why|do i|can i|should i)\b", s
    ) and not ADVICE.search(s):
        return None
    if (
        RESOURCE.search(s)
        and ADVICE.search(s)
        and not re.search("complaint|புகார்|evidence|documents|proof|ஆதார", s)
    ):
        return "guidance"
    if (
        RESOURCE.search(s)
        and FUTURE.search(s)
        and not re.search(r"\?|how |where |what |complaint|report|எப்படி", s)
    ):
        return "uncertain"
    if re.search(
        r"^(?:i|we)\s+(?:plan|might|may|should|will|want|need|am going to)\b", s
    ) and not re.search("complaint|report", s):
        return "uncertain"
    if re.search(
        r"\b(?:wish|planning|trying|tried|considering|intending|supposed|pretend|unless|before i|almost|hope|intend|expect)\b|போகிற|முயற்சி",
        s,
    ):
        return "uncertain"
    if re.search(r"கிறேன்|கின்றேன்|யோசி|விரும்ப|முயல", s):
        return "uncertain"
    if (
        PAST.search(s)
        and FIRST_PERSON.search(s)
        and not re.search(
            r"\?|^(?:if|what|why)|\b(?:if|hacked|scam|fraud|stolen|someone|they|was|were|got|said|told|asked)\b|மோசடி",
            s,
        )
    ):
        return "completed"
    return None


@dataclass(frozen=True)
class Revision:
    amount: float | None = None


def money_revision(s, ctx, competing):
    """None means no proposal. Empty Revision means ask, never guess a target."""
    expanded = scaled_money.expand(s)
    if expanded is None:
        if CHANGE.search(s) or (ctx.facts.get("financialLoss") and LOSS.search(s)):
            return Revision()
        return None
    s = expanded
    # An explicit total names the loss, even if no earlier amount was saved.
    if re.fullmatch(r"my total loss (?:was|is) (?:₹|inr |rs\.? )?[0-9]{1,9}(?:\.[0-9]{1,2})?[.!]?", s):
        s = "correction: " + s
    # A verification preamble does not qualify the amount as a time.
    s = re.sub(
        r"^after (?:checking|reviewing|verifying|rechecking) (?:my |the )?(?:bank )?(?:statement|records?|balance|ledger)[, ]+",
        "",
        s,
    )
    # An explicit first-person correction names the loss even without
    # the noun "loss". Keep transaction, uncertainty and competing guards.
    if ctx.facts.get("financialLoss") and re.fullmatch(
        r"(?:actually|sorry|correction|oops)[,: ]+i lost (?:rs\.?|₹|inr)\s*[\d,.]+[.! ]*", s
    ):
        s = re.sub(r"\bi lost\b", "my loss was", s)
    money = LOSS.search(s) or AMOUNT.search(s)
    old = ctx.facts.get("financialLoss")
    old_value = old.value.get("amount") if old and isinstance(old.value, dict) else None
    pronoun = re.search(r"\b(?:it|this|that|adha[iu]?|atha|idha|meant)\b|அதை|இதை", s)
    if (
        old
        and competing
        and re.search(r"\d", s)
        and re.search(r"chang|revis|amend|updat|correct|மாற்ற|திருத்த|ma+th|thiruth", s)
        and not LOSS.search(s)
    ):
        return Revision()
    denied = re.search(r"\b(?:not|illa[i]?|alla|instead of)\b|இல்லை|அல்ல|பதிலாக", s)
    if (
        old
        and re.search(r"\d", s)
        and re.search(r"(?:another|additional|extra|second|separate|மேலும்|மற்றொரு)", s)
        and re.search(r"lost|paid|amount|debit|₹|inr|இழ", s)
    ):
        return Revision()
    if not re.search(r"\d", s) or not (
        money
        or TRANSACTION.search(s)
        or (pronoun or re.search(r"₹|rupees|inr|lost|இழந்தேன்", s))
        and old_value is not None
    ):
        return None
    if re.search(
        r"\b(?:asked|told|suggested|says?|said|reported by|claims?|alleged|denied|quoted|requested|whether|forgot|doubt|guess|presume|suppose|uncertain|theriyala|sonnanga)\b|சொன்னார்|சொன்னாங்க|கூறினார்|தெரியல|ஐயம்",
        s,
    ):
        return Revision()
    if old and re.search(
        r"\b(?:additional|another|second|extra|separate|further)\b|மற்றொரு|வேறு", s
    ):
        return Revision()
    if TRANSACTION.search(s) and old and not LOSS.search(s):
        return Revision()
    if (
        old
        and re.search(r"\b(?:i lost|paid|debited|transferred)\b|இழந்தேன்", s)
        and not CHANGE.search(s)
    ):
        return Revision()
    if (
        not CHANGE.search(s)
        and not (money and denied)
        and not (old_value is not None and LOSS.search(s))
    ):
        return None
    if re.search(
        r"(?:[-+/]|\b(?:usd|eur|gbp)|[$€])\s*\d|\d(?:[a-z]|[.,]\d{3,}\d|,\d{1,2}(?!\d))|\b(?:didn't|did not|isn't|wasn't|is not|was not|wrong|don't|cannot|around|about|approximately|estimated|between|either|less|more|than|from|date|code|number)\b|சந்தேக|சுமார்",
        s,
    ):
        return Revision()
    if not old and not LOSS.search(s):
        return Revision()
    if not money and not re.fullmatch(
        r"(?:(?:actually|sorry|correction|oops|wait|no)[,: ]+)?(?:it was|it is|make (?:that|it)|change (?:it|that) to|i meant|adha|atha|idha|அதை|இதை)\s*(?:₹|rs\.?|inr)?\s*[\d,.]+(?:\s*(?:instead|rupees|nu|ku|ah|ஆக|என|மாற்ற\S*|ma+th\w*|,? not [\d,]+))*[.! ]*",
        s,
    ):
        return Revision()
    numbers = list(NUMBER.finditer(s))
    if (
        not numbers
        or len(numbers) > 2
        or re.search(
            r"\?|[-/:]\s*\d|\b(?:otp|pin|id|date|time|year|phone|maybe|possibly|might|could|would|should(?! be \d)|if|never|don't|not sure|or)\b|இல்லாமல்|வேண்டாம்|தெரியவில்லை|வேண்டுமா|லாமா|மாற்றாத|முடியுமா|pannalama",
            s,
        )
    ):
        return Revision()
    if re.search(
        r"\b(?:later|before|after|yesterday|tomorrow|days?|hours?|minutes?|months?|weeks?|am|pm|percent|refund|balance|requested|quoted|demanded|disputed)\b|%|சதவீதம்|நாள்",
        s,
    ):
        return Revision()
    if TRANSACTION.search(s) or (competing and not LOSS.search(s)):
        return Revision()
    if not money and (
        not old
        or (
            ctx.pending_question not in (None, "category", "financialLoss")
            and not re.search("₹|rupees|inr", s)
        )
    ):
        return Revision()
    if re.search(r"\b(?:further|other)\b", s):
        return Revision()
    values = [float(n[0].replace(",", "")) for n in numbers]
    if denied:
        if len(values) != 2:
            return Revision()
        index = 1 if denied[0] in {"not", "instead of"} else 0
        if (
            values[index] != old_value
            or not numbers[0].end() <= denied.start() < numbers[1].start()
        ):
            return Revision()
        values.pop(index)
    if len(values) != 1 or values[0] > 100_000_000:
        return Revision()
    return Revision(values[0])


# An unresolved request needs a target. Keep script marks attached to the
# Tamil stem. Do not apply this test to numeric replies or actual incident cues.
REFERENT = re.compile(
    r"\b(?:this|that|these|those|it|one|ones|them|which|next|other|same|above|former|latter|idhu|ithu|idha\w*|adha\w*|athu\w*|adhu\w*|edhu|edha\w*|ap+\w*rom|adutha\w*|endha|andha|indha)\b"
    r"|(?:இத|அத|எத|இதை|அதை|அந்த|இந்த|அடுத்து|மற்றது|எந்த|பிறகு|அடுத்த)"
)
REQUEST = re.compile(
    r"\b(?:help|assist|fix|sort|handle|change|update|correct|edit|revise|adjust|switch|replace|amend|modify|clarify|guide|understand|mean|choose|pick|do|need|show|tell|explain|remind|repeat|which|what|where|when|how|why|next|again|enna|ep+adi|epdi|e[dth]+a\w*|ma+a?th\w*|thiruth\w*|pann\w*|soll\w*|puriy\w*|udhavi)\b"
    r"|உதவ|மாற்ற|திருத்த|செய்|விளக்|தெரி|புரி|வேண்|என்ன|எந்த|எது|எதை|எப்படி|சொல்|அடுத்து|தேர்வு|\?"
)
SUBJECT = re.compile(
    r"\b(?:bank|account|profile|login|transaction|money|amount|app|platform|service|case|card|access|device|phone|payment|otp|password|pin|upi|complaint|crime|cyber\w*|report\w*|draft|police|scam|fraud|safe\w*|protect\w*|phish\w*|threat\w*|hack\w*|proof|screenshot\w*|attachment\w*|evidence|documents?|data|store|save|location|keep|retain|privacy|personal|website|site|url|link|portal|track|status|recover\w*|puga+r|panam|kaasu|aatharam|thogai|incident|identity|harass\w*|photo|message|email|gmail|instagram|whatsapp)\b"
    r"|கணக்|புகா|வங்கி|கடவுச்|அறிக்|செயலி|பணம்|இழப்|ஆதார|சான்ற|மோசடி|ஆவண|தகவல்|தனியுரிமை|மிரட்ட|தள|இணைப்|பாதுகா|எண்|திருட|படம்|கடன்|சேமி|இருப்பிட|மீட்க|மின்னஞ்ச|செய்தி"
)


def needs_target(s, grounded):
    if re.search(r"\d", s) or SUBJECT.search(s) or len(s.split()) > 14:
        return False
    edit = re.search(
        r"\b(?:change|edit|modify|adjust|revise|update|replace|correct|fix|ma+th\w*|thiruth\w*)\b|திருத்த|மாற்ற",
        s,
    )
    if (
        edit
        and REFERENT.search(s)
        and not re.search(r"^(?:does|did|would|will|could) (?:that|it|this)\b", s)
    ):
        return True
    if grounded:
        return False
    return bool(
        (REFERENT.search(s) and REQUEST.search(s))
        or re.search(r"\b(?:help|assist|clarify|udhavi|assistance)\b|உதவி", s)
        or re.fullmatch(
            r"(?:please |kindly )?(?:continue|proceed|go ahead|repeat|clarify|explain|why|how|what|which|again|enna|என்ன|எப்படி|புரியவில்லை|சொல்லுங்கள்)[.!? ]*",
            s,
        )
    )
