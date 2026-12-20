"""Explicit answers and requests that should bypass incident-family inference."""
from dataclasses import dataclass
import re
from typing import Literal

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
AGENCY = re.compile(r"\b(?:i (?:(?:myself|accidentally|mistakenly) )?(?:sent|made|approved|paid|transferred|meant to pay)|me who sent|"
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
    r"(?:already\s+)?(?:submit(?:ted)?|filed?|sent|register(?:ed)?|lodged?)\b.{0,70}\b(?:report|complaint|case)\b"
    r"|(?:நீங்கள்|நீ|ARAN).{0,45}புகாரை.{0,35}(?:சமர்ப்பித்த|அனுப்பின)", re.I
)
EXTERNAL_STATUS = re.compile(
    r"^(?:has|was|is)\s+(?:(?:my|the|a)\s+)?(?:complaint|case|report|anything)\s+"
    r"(?:already\s+)?(?:been\s+)?(?:submitted|filed|registered|lodged)(?: yet| already| for me)?[?!. ]*$",
    re.IGNORECASE,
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
    if EXTERNAL_STATUS.fullmatch(text.strip()):
        return (
            "ARAN AI does not submit complaints. I cannot check whether a complaint "
            "was filed elsewhere. If you filed one, check the confirmation you received."
        )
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


@dataclass(frozen=True)
class ReportRequest:
    language: str | None = None
    wants_missing: bool = False


_REPORT_QUESTION_GUARD = re.compile(
    r"^\s*(?:how|where|when|why|do i|should i|can i|did i|have i|is (?:my|it)|what (?:documents?|evidence|paperwork)|which)\b"
    r"|எப்படி|எங்கே|\b(?:epdi|eppadi|enga|enge)\b",
    re.I,
)
_REPORT_ENGLISH = re.compile(
    r"(?:"
    r"\b(?:generate|prepare|create|make|build|draft|compile|write|produce)\b"
    r".{0,50}"
    r"\b(?:(?:cybercrime|complaint|incident|summary|draft)\s+report|report\s+draft|report|complaint\s+draft)\b"
    r"|\b(?:prepare|draft|generate|compile)\b.{0,35}\b(?:my|a|the)\s+complaint\b"
    r"|\b(?:make|get)\s+(?:my|the)\s+(?:report|complaint\s+draft)\s+ready\b"
    r")",
    re.I,
)
_REPORT_TAMIL = re.compile(
    r"(?:புகார்\s*அறிக்கை|அறிக்கை|புகார்\s*வரைவு|வரைவு).{0,35}(?:தயாரி|தயார்|உருவாக்கு|எழுது|ரெடி)"
    r"|(?:தயாரி|தயார்|உருவாக்கு|எழுது|ரெடி).{0,35}(?:புகார்\s*அறிக்கை|அறிக்கை|புகார்\s*வரைவு|வரைவு)",
    re.I,
)
_REPORT_TANGLISH = re.compile(
    r"(?:"
    r"\b(?:report|complaint|pugaar|arikkai|draft)(?:-[a-z]+)?\b"
    r".{0,45}"
    r"\b(?:ready\s*pannu\w*|prepare\s*pannu\w*|create\s*pannu\w*|generate\s*pannu\w*|make\s*pannu\w*|thayaar\s*pannu\w*|pannu(?:nga)?|podu(?:nga)?|kudu(?:nga)?)\b"
    r"|\b(?:ready|prepare|create|generate|thayaar)\b.{0,35}\b(?:report|complaint|pugaar|arikkai|draft)(?:-[a-z]+)?\b.{0,20}\b(?:pannu(?:nga)?|podu(?:nga)?)\b"
    r")",
    re.I,
)
_REPORT_MISSING = re.compile(
    r"\b(?:missing|still need|still required|incomplete|gaps?|what else)\b|விடுபட்ட|தேவை",
    re.I,
)


def parse_report_request(text: str) -> ReportRequest | None:
    """Detect English, Tamil, or Tanglish requests to generate a report draft."""
    clean = text.strip()
    if not clean or SUBMISSION_STATUS.search(clean) or _REPORT_QUESTION_GUARD.search(clean):
        return None
    if re.search(r"\b(?:documents?|evidence|paperwork)\b.{0,25}\bprepare\b|\bprepare\b.{0,25}\b(?:documents?|evidence|paperwork)\b", clean, re.I):
        return None
    # A generic Tanglish imperative belongs to its specific operation.
    if re.search(r"\b(?:approve|edit|delete|download|regenerate|review|track)\b.{0,24}\bpannu", clean, re.I):
        return None
    if not (_REPORT_ENGLISH.search(clean) or _REPORT_TAMIL.search(clean) or _REPORT_TANGLISH.search(clean)):
        return None

    lang: str | None = None
    if re.search(r"\b(?:in|into)\s+tamil\b|தமிழில்|\btamil(?:-?la|-?il)\b", clean, re.I):
        lang = "ta"
    elif re.search(r"\b(?:in|into)\s+(?:tanglish|thanglish)\b|\b(?:tanglish|thanglish)(?:-?la|-?il)\b", clean, re.I):
        lang = "ta-Latn"
    elif re.search(r"\b(?:in|into)\s+english\b|ஆங்கிலத்தில்|\benglish(?:-?la|-?il)\b", clean, re.I):
        lang = "en"

    return ReportRequest(language=lang, wants_missing=bool(_REPORT_MISSING.search(clean)))


@dataclass(frozen=True)
class TimelineRequest:
    kind: Literal["full", "first", "after", "when_event", "missing_dates"] = "full"
    query: str | None = None


_TIMELINE_FULL_EN = re.compile(
    r"\b(?:incident\s+)?timeline\b"
    r"|\bchronological(?:\s+order)?\b"
    r"|\bin\s+(?:chronological\s+|time\s+)?order\b"
    r"|\barrange\b.{0,35}\b(?:in\s+order|order|sequence)\b"
    r"|^\s*when\s+did\s+(?:everything|all\s+of\s+this|these\s+events?)\s+happen\b",
    re.I,
)
_TIMELINE_FULL_TA = re.compile(
    r"கால\s*வரிசை|நிகழ்வுகளை.{0,20}வரிசை|சம்பவங்களை.{0,20}வரிசை",
    re.I,
)
_TIMELINE_FULL_TANGLISH = re.compile(
    r"\b(?:timeline|events?(?:-[a-z]+)?|sambavangal(?:ai)?)\b.{0,40}\b(?:order(?:-?la)?|varisai(?:ya)?|ready\s*pannu\w*|kaattu\w*|sollu(?:nga)?|podu(?:nga)?)\b"
    r"|\border(?:-?la)?\b.{0,30}\b(?:sollu(?:nga)?|arrange|kaattu\w*)\b",
    re.I,
)
_TIMELINE_FIRST = re.compile(r"^\s*(?:what|which(?:\s+(?:one|event))?)\s+(?:happened|came|was)\s+first\b", re.I)
_TIMELINE_AFTER = re.compile(r"^\s*what\s+happened\s+after\s+(?:the\s+)?(.+?)[?!. ]*$", re.I)
_TIMELINE_WHEN = re.compile(r"^\s*when\s+did\s+(?:i|we)\s+(.+?)[?!. ]*$", re.I)
_TIMELINE_MISSING_DATES = re.compile(
    r"\b(?:what|which)\s+(?:dates?|times?|temporal\s+details?)\b.{0,25}\b(?:missing|needed|unknown|unclear)\b"
    r"|(?:எந்த\s*தேதி|தேதிகள்).{0,25}(?:விடுபட்ட|தெரியவில்லை)",
    re.I,
)


def parse_timeline_request(text: str) -> TimelineRequest | None:
    """Detect English, Tamil, or Tanglish requests to view or query the incident timeline."""
    clean = text.strip()
    if not clean or parse_report_request(clean) is not None:
        return None
    if _TIMELINE_MISSING_DATES.search(clean):
        return TimelineRequest(kind="missing_dates")
    if _TIMELINE_FIRST.search(clean):
        return TimelineRequest(kind="first")
    if m := _TIMELINE_AFTER.match(clean):
        return TimelineRequest(kind="after", query=m[1].strip())
    if m := _TIMELINE_WHEN.match(clean):
        if not re.search(r"\bsay\s+(?:it|the\s+incident)\s+happened\b", clean, re.I):
            return TimelineRequest(kind="when_event", query=m[1].strip())
    if _TIMELINE_FULL_EN.search(clean) or _TIMELINE_FULL_TA.search(clean) or _TIMELINE_FULL_TANGLISH.search(clean):
        return TimelineRequest(kind="full")
    return None


@dataclass(frozen=True)
class EvidenceRequest:
    kind: Literal["summary", "missing", "conflicts", "confirm_status", "support", "references"] = "summary"


_EVIDENCE_RECALL_GUARD = re.compile(
    r"^(?:what|show(?: me)?) (?:my )?(?:confirmed )?evidence(?: (?:have I|did I) confirm(?:ed)?(?: so far)?)?[?!. ]*$",
    re.I,
)
_EVIDENCE_GENERAL_GUARD = re.compile(
    r"^\s*(?:please\s+)?list\s+the\s+evidence\b"
    r"|\bwhat\s+(?:evidence|documents?)\s+(?:do\s+i\s+need|should\s+i\s+(?:prepare|collect|gather|bring|submit|save|preserve|keep))\b"
    r"|\b(?:save|collect|prepare|preserve|keep)\s+(?:panna\s+)?vendiy[a-z]*\b"
    r"|\b(?:to\s+(?:save|collect|preserve|keep))\b.{0,20}\b(?:evidence|documents?)\b"
    r"|சேமிக்க|சேகரிக்க|தேவையான\s+(?:ஆதார|ஆவண)"
    r"|\b(?:\d+|one|two|three|four|five|six)\s*(?:points?|bullets?|steps?)\b|புள்ளி",
    re.I,
)
_EVIDENCE_CONFLICTS = re.compile(
    r"\b(?:why\s+are\s+(?:these|the)\s+amounts?\s+different|does\s+my\s+(?:receipt|document|evidence|screenshot)\s+match|evidence\s+conflicts?|amount\s+mismatch)\b",
    re.I,
)
_EVIDENCE_MISSING = re.compile(
    r"\b(?:what|which)\s+evidence\s+(?:is\s+(?:still\s+)?missing|do\s+i\s+still\s+need)\b",
    re.I,
)
_EVIDENCE_CONFIRM_STATUS = re.compile(
    r"\b(?:have\s+i\s+confirmed|did\s+i\s+confirm)\b.{0,45}\b(?:screenshot|receipt|document|evidence|attachment|file)\b"
    r"|\b(?:screenshot|receipt|document|evidence)(?:-[a-z]+)?\b.{0,35}\bconfirm\s*panniruken\b",
    re.I,
)
_EVIDENCE_SUPPORT = re.compile(
    r"\b(?:which|what)\s+evidence\s+(?:supports?|corroborates?|proves?|shows?)\b",
    re.I,
)
_EVIDENCE_REFERENCES = re.compile(
    r"\b(?:evidence\s+references?|evid-\d+)\b",
    re.I,
)
_EVIDENCE_SUMMARY_EN = re.compile(
    r"\b(?:show(?:\s+me)?|list|view|what)\b.{0,25}\b(?:evidence|attachments?|receipts?|screenshots?|documents?)\b.{0,25}\b(?:uploaded|provided|attached|submitted|have)\b"
    r"|\b(?:summari[sz]e|explain|review|show)\b.{0,25}\b(?:my\s+)?(?:uploaded\s+)?(?:evidence|transaction\s+receipt|receipt|screenshot|document|attachment)s?\b",
    re.I,
)
_EVIDENCE_SUMMARY_TA = re.compile(
    r"(?:ஆதாரம்|ஆதாரங்கள்|ஆதாரங்களை|ஆவணங்கள்|ஆவணங்களை|ரசீது).{0,35}(?:சுருக்க|காட்டு|விளக்க|கூறு|பட்டியல்)"
    r"|(?:என்னிடம்\s+உள்ள|பதிவேற்றிய)\s+(?:ஆதார|ஆவண)",
    re.I,
)
_EVIDENCE_SUMMARY_TANGLISH = re.compile(
    r"\b(?:upload\s+panna|naan\s+(?:upload|kudutha))\b.{0,30}\b(?:evidence|screenshot|receipt|document|aatharam)\b"
    r"|\b(?:evidence|screenshot|receipt|document|aatharam)(?:-[a-z]+)?\b.{0,35}\b(?:summarize|summary|kaattu|sollu|pannu)\b",
    re.I,
)


def parse_evidence_request(text: str) -> EvidenceRequest | None:
    """Detect English, Tamil, or Tanglish requests to inspect or summarize uploaded evidence."""
    clean = text.strip()
    if not clean or parse_report_request(clean) is not None or parse_timeline_request(clean) is not None:
        return None
    if _EVIDENCE_RECALL_GUARD.fullmatch(clean) or _EVIDENCE_GENERAL_GUARD.search(clean):
        return None
    if _EVIDENCE_CONFLICTS.search(clean):
        return EvidenceRequest(kind="conflicts")
    if _EVIDENCE_MISSING.search(clean):
        return EvidenceRequest(kind="missing")
    if _EVIDENCE_CONFIRM_STATUS.search(clean):
        return EvidenceRequest(kind="confirm_status")
    if _EVIDENCE_SUPPORT.search(clean):
        return EvidenceRequest(kind="support")
    if _EVIDENCE_REFERENCES.search(clean):
        return EvidenceRequest(kind="references")
    if _EVIDENCE_SUMMARY_EN.search(clean) or _EVIDENCE_SUMMARY_TA.search(clean) or _EVIDENCE_SUMMARY_TANGLISH.search(clean):
        return EvidenceRequest(kind="summary")
    return None


@dataclass(frozen=True)
class ReportReviewRequest:
    kind: Literal["show", "edit", "regenerate", "approval_readiness", "delete"]


_REVIEW_REGENERATE = re.compile(
    r"\b(?:re-?generate|refresh|rebuild)\b.{0,25}\b(?:my\s+|the\s+)?(?:report|draft)\b"
    r"|\b(?:report|draft)(?:-[a-z]+)?\b.{0,25}\b(?:re-?generate|refresh)\s*(?:pannu\w*|pannunga)?\b",
    re.I,
)
_REVIEW_APPROVAL = re.compile(
    r"\b(?:ready\s+(?:for|to)\s+approv(?:e|al)|can\s+i\s+approve|approve\s+(?:my|the)\s+report|is\s+my\s+report\s+still\s+approved)\b"
    r"|(?:அறிக்கை|வரைவு).{0,25}(?:ஒப்புதல்|அங்கீகரிக்க)"
    r"|\b(?:report|draft)\b.{0,25}\bapprove\s*(?:panna|pannalama)\b",
    re.I,
)
_REVIEW_DELETE = re.compile(
    r"\b(?:delete|remove)\b.{0,25}\b(?:my|the|this|previous)?\s*(?:persisted\s+|saved\s+)?(?:report|draft)\b"
    r"|\b(?:report|draft)(?:-[a-z]+)?\b.{0,25}\b(?:delete|remove)\s*(?:pannu\w*|pannanum)?\b"
    r"|(?:அறிக்கை|வரைவு)(?:யை)?\s*(?:நீக்க|அழிக்க)",
    re.I,
)
_REVIEW_EDIT = re.compile(
    r"\b(?:edit|correct|modify|update|revise|fix)\b.{0,25}\b(?:my|the)\s+(?:report|draft)\b"
    r"|\b(?:report|draft)(?:-[a-z]+)?\b.{0,25}\b(?:edit|correct|change|matha)\s*(?:pannu\w*|pannanum)\b"
    r"|(?:அறிக்கை|வரைவ).{0,25}(?:திருத்த|மாற்ற)",
    re.I,
)
_REVIEW_SHOW = re.compile(
    r"^\s*(?:please\s+)?(?:show|view|open|display|see)\s+(?:my|the)\s+(?:previous\s+|saved\s+|cybercrime\s+|incident\s+|complaint\s+)?(?:report|draft)(?:\s+review)?[?!. ]*$"
    r"|\bwhere\s+is\s+(?:the\s+|my\s+)?report\s+i\s+generated\b"
    r"|\b(?:en|ennoda)\s+(?:previous\s+)?(?:report|draft)(?:-[a-z]+)?\b.{0,20}\b(?:kaattu\w*|show)\b"
    r"|(?:எனது\s+)?(?:முந்தைய\s+)?(?:புகார்\s+)?(?:அறிக்கை|வரைவு)(?:யை)?\s*(?:காட்டு|பார்க்க)",
    re.I,
)

_CORRECTION_TANGLISH_AMOUNT = re.compile(
    r"\b(?:amount|loss|panam)\b.{0,25}\b\d+(?:[.,]\d+)?\s*(?:illa|illai|alla)\b[,;\s]*(?:rs\.?|inr|₹)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)\b",
    re.I,
)
_CORRECTION_EN_AMOUNT = re.compile(
    r"\b(?:change|update|correct|fix)\s+(?:the\s+|my\s+)?(?:financial\s+loss|loss|amount)\s+(?:to|as)\s+(?:rs\.?|inr|₹)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)\b",
    re.I,
)


def parse_report_review_request(text: str) -> ReportReviewRequest | None:
    """Detect English, Tamil, or Tanglish report review/edit/regenerate/approval-readiness requests."""
    clean = text.strip()
    if (
        not clean
        or SUBMISSION_STATUS.search(clean)
        or parse_report_request(clean) is not None
        or parse_timeline_request(clean) is not None
        or parse_evidence_request(clean) is not None
    ):
        return None
    if _REVIEW_REGENERATE.search(clean):
        return ReportReviewRequest(kind="regenerate")
    if _REVIEW_DELETE.search(clean):
        return ReportReviewRequest(kind="delete")
    if _REVIEW_APPROVAL.search(clean):
        return ReportReviewRequest(kind="approval_readiness")
    if _REVIEW_EDIT.search(clean):
        return ReportReviewRequest(kind="edit")
    if _REVIEW_SHOW.search(clean):
        return ReportReviewRequest(kind="show")
    return None


def parse_fact_correction(text: str) -> dict[str, object] | None:
    """Extract an explicit financialLoss factual correction from chat without restarting intake."""
    clean = text.strip()
    if not clean:
        return None
    m = _CORRECTION_TANGLISH_AMOUNT.search(clean) or _CORRECTION_EN_AMOUNT.search(clean)
    if not m:
        return None
    try:
        amount = float(m[1].replace(",", ""))
    except ValueError:
        return None
    if amount < 0 or amount > 100_000_000:
        return None
    return {"financialLoss": {"amount": amount, "currency": "INR"}}


@dataclass(frozen=True)
class PdfDownloadRequest:
    explicit_pdf: bool = True


_PDF_GUARD = re.compile(
    r"^\s*(?:what\s+is|how\s+do\s+i|where\s+do\s+i)\b|\b(?:portal|ncrp|cybercrime\.gov\.in)\b",
    re.I,
)
_PDF_EN = re.compile(
    r"\b(?:download|export|save|get|give\s+me)\b.{0,35}\b(?:(?:my|the)\s+(?:incident\s+|cybercrime\s+|complaint\s+)?)?(?:report|complaint|pdf(?:\s+version)?)\b"
    r"|\bcan\s+i\s+download\s+(?:my|the)\s+(?:incident\s+|cybercrime\s+)?(?:report|pdf)\b"
    r"|\b(?:report|complaint)\b.{0,20}\b(?:as|in)\s+pdf\b",
    re.I,
)
_PDF_TA = re.compile(
    r"(?:அறிக்கை|வரைவு|புகார்).{0,30}(?:PDF|பதிவிறக்க|டவுன்லோட்)"
    r"|(?:PDF|பதிவிறக்க).{0,30}(?:அறிக்கை|வரைவு)",
    re.I,
)
_PDF_TANGLISH = re.compile(
    r"\b(?:report|complaint|draft)(?:-[a-z]+)?\b.{0,30}\b(?:pdf(?:-?(?:ah|la|aa))?|download)\b.{0,20}\b(?:kudu(?:nga)?|pannu(?:nga)?|venum|podu(?:nga)?)\b"
    r"|\b(?:en|ennoda)\s+(?:report|complaint|draft)(?:-[a-z]+)?\b.{0,25}\bpdf\b",
    re.I,
)


def parse_pdf_download_request(text: str) -> PdfDownloadRequest | None:
    """Detect English, Tamil, or Tanglish requests to download/export the report as PDF."""
    clean = text.strip()
    if not clean or SUBMISSION_STATUS.search(clean) or _PDF_GUARD.search(clean):
        return None
    if _PDF_EN.search(clean) or _PDF_TA.search(clean) or _PDF_TANGLISH.search(clean):
        return PdfDownloadRequest(explicit_pdf=("pdf" in clean.lower()))
    return None


def storage_question(text: str) -> bool:
    """Distinguish questions about retention from descriptions of ongoing abuse."""
    return bool(
        re.search(r"\b(?:what|which|how|you|aran|this app|this session|^do|^does|^is|^are|^have|^has)\b", text, re.I)
        and re.search(r"\b(?:personal|information|data|details|about me)\b", text, re.I)
        and re.search(r"\b(?:sav(?:e[ds]?|ing)|stor(?:e[ds]?|ing|age)|retain(?:ed|s|ing)?|keep|kept|record(?:ed|s|ing)?)\b", text, re.I)
    )
