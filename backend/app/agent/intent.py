"""Explicit answers and requests that should bypass incident-family inference."""
import re

from app.agent.detector import CATEGORIES

ALIASES = {name.casefold(): code for code, name in CATEGORIES.items()}
ALIASES.update({code.replace("_", " "): code for code in CATEGORIES})
ALIASES.update({
    "payment fraud": "financial_fraud", "bank fraud": "financial_fraud",
    "financial / upi fraud": "upi_fraud", "shopping fraud": "fake_website",
    "fake website / shopping fraud": "fake_website", "email account compromise": "email_hacking",
    "social media account hacking": "social_media_hacking", "identity misuse": "identity_theft",
    "harassment": "online_harassment", "other cybercrime": "other",
})

MISTAKE = re.compile(
    r"\b(?:wrong (?:recipient|beneficiary|contact|account|person)|by mistake|accidentally paid|"
    r"thapp[a-z]* (?:number|contact|pay)|wrong (?:number|person) ku)\b|தவறுதலாக|தவறான எண்ணுக்கு", re.I)
AGENCY = re.compile(r"\b(?:i (?:myself )?(?:sent|made|approved|paid|meant to pay)|me who sent|"
                    r"naan(?:ey)?|naane)\b|நானே", re.I)
SUSPICION = re.compile(r"\b(?:tricked|threatened|coerced|scam\w*|fraud\w*|deceived|unauthori[sz]ed|"
                       r"pretend\w*|impersonat\w*|without (?:my )?(?:permission|consent))\b|ஏமாற்ற|மிரட்டி", re.I)


GREETINGS = {
    "en": "Hi, I’m ARAN AI, your cybercrime reporting assistant. How can I help? Tell me briefly what happened. Please don’t share passwords, OTPs, or UPI PINs.",
    "ta": "வணக்கம்! நான் ARAN AI, இணையக் குற்றம் குறித்து புகார் அளிக்க உதவும் உதவியாளர். உங்களுக்கு என்ன உதவி வேண்டும்? நடந்ததைச் சுருக்கமாகச் சொல்லுங்கள். கடவுச்சொல், OTP அல்லது UPI PIN பகிர வேண்டாம்.",
    "ta-Latn": "Vanakkam! Naan ARAN AI, cybercrime report panna udhavura assistant. Enna udhavi venum? Enna nadandhuchu-nu short-ah sollunga. Password, OTP, UPI PIN share panna vendam.",
}


def greeting(text, preferred=None):
    clean = text.strip().casefold()
    for lang, pattern in (
        ("ta", r"(?:வணக்கம்|ஹாய்|ஹலோ)"),
        ("ta-Latn", r"(?:vanakkam|vanakam)"),
        ("en", r"(?:hi|hello|hey|good morning|good afternoon|good evening)(?:\s+(?:aran(?:[ .]?ai)?|there))?"),
    ):
        if re.fullmatch(pattern + r"[\s!,.?👋]*", clean):
            return GREETINGS.get(preferred, GREETINGS[lang])
    return None


def explicit_category(text):
    return ALIASES.get(" ".join(text.casefold().strip(" .!?").split()))


def nonincident_intent(text):
    if AGENCY.search(text) and MISTAKE.search(text) and not SUSPICION.search(text):
        return "mistaken_payment"
    if re.match(r"\s*(?:what (?:is|are|does)|define|explain (?:the meaning of|the difference between))\b", text, re.I):
        if not re.search(r"\b(?:my|me|mine|happened|received)\b", text, re.I):
            return "general_question"
    return None
