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
    r"\b(?:wrong (?:upi\s+)?(?:recipient|beneficiary|contact|account|person|number)|by mistake|accidentally paid|"
    r"thapp[a-z]* (?:number|contact|pay)|wrong (?:number|person) ku)\b|தவறுதலாக|தவறான எண்ணுக்கு", re.I)
AGENCY = re.compile(r"\b(?:i (?:myself )?(?:sent|made|approved|paid|meant to pay)|me who sent|"
                    r"naan(?:ey)?|naane)\b|நானே|நான்", re.I)
SUSPICION = re.compile(r"\b(?:tricked|threatened|coerced|scam\w*|fraud\w*|deceived|unauthori[sz]ed|"
                       r"pretend\w*|impersonat\w*|without (?:my )?(?:permission|consent))\b|ஏமாற்ற|மிரட்டி", re.I)


NEGATED_SCAM = re.compile(
    r"\b(?:(?:no one|nobody|not an?|not|no)\s+(?:scam(?:med)?|fraud|deceived|tricked)"
    r"|(?:scam|fraud|mosadi)\s+(?:illa(?:i)?|kidaiyaadhu|kidayadhu))\b"
    r"|மோசடி\s+(?:இல்லை|கிடையாது)", re.I
)
SUBMISSION_STATUS = re.compile(
    r"\b(?:did|have|has)\s+(?:you|the app|aran(?:[ .]?ai)?)\s+"
    r"(?:already\s+)?(?:submit(?:ted)?|filed?|sent)\b.{0,70}\b(?:report|complaint|case)\b"
    r"|(?:நீங்கள்|நீ|ARAN).{0,45}புகாரை.{0,35}(?:சமர்ப்பித்த|அனுப்பின)", re.I
)
SUBMISSION_REPLIES = {
    "en": "No. ARAN AI does not submit complaints to the police or the official portal. It can help you prepare a draft. After you submit a trackable complaint on the official portal, use the acknowledgement number it issues to check the status.",
    "ta": "இல்லை. ARAN AI புகாரைக் காவல்துறைக்கோ அதிகாரப்பூர்வ இணையதளத்துக்கோ சமர்ப்பிக்காது. புகார் வரைவைத் தயார் செய்ய உதவும். அதிகாரப்பூர்வ தளத்தில் புகாரைச் சமர்ப்பித்த பின், அங்கு கிடைக்கும் ஒப்புகை எண்ணைப் பயன்படுத்தி நிலையைப் பார்க்கலாம்.",
    "ta-Latn": "Illa. ARAN AI complaint-ai police-kko official portal-kko submit pannaadhu. Draft ready panna udhavum. Official portal-la neenga submit pannina piragu, ange kidaikkura acknowledgement number-ai vechu status check pannunga.",
}


def suspected_fraud(text):
    return bool(SUSPICION.search(NEGATED_SCAM.sub(" ", text)))


def mistaken_payment(text):
    return bool(AGENCY.search(text) and MISTAKE.search(text) and not suspected_fraud(text))


def payment_under_deception(text):
    return bool(AGENCY.search(text) and MISTAKE.search(text)
                and suspected_fraud(text)
                and re.search(r"\b(?:upi|money|payment|transfer|rupees|panam)\b|பணம்|₹", text, re.I))


def submission_status(text, lang):
    return SUBMISSION_REPLIES.get(lang, SUBMISSION_REPLIES["en"]) if SUBMISSION_STATUS.search(text) else None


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
    if mistaken_payment(text):
        return "mistaken_payment"
    if re.match(r"\s*(?:what (?:is|are|does)|define|explain (?:the meaning of|the difference between))\b", text, re.I):
        if not re.search(r"\b(?:my|me|mine|happened|received)\b", text, re.I):
            return "general_question"
    return None
