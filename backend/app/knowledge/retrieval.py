"""Controlled intent routing and category-aware retrieval of reviewed sections."""

import re
from datetime import date, timedelta
from sqlalchemy import select, func, literal_column
from app.agent.diagnostics import measure, record
from app.agent.intent import mistaken_payment, payment_under_deception, suspected_fraud
from app.knowledge.models import Section, Source
from app.knowledge.ingest import approved_url

INTENTS = {
    "track": r"\b(track|acknowledgement|check status|complaint status)\b|நிலை|status (?:epdi |eppadi )?paa?k",
    "evidence": r"\b(evidence|documents?|proof|screenshots?|attachments?|paperwork)\b|ஆவணம்|ஆதாரம்|aatharam",
    "mistake": r"(?:wrong|mistaken|accidental) (?:recipient|person|payment|transfer)|transferred .*by mistake",
    "financial": r"(unauthori[sz]ed|without my permission|fraud|scam|stole[n]?).*(upi|money|bank|payment|transaction)|(?:upi|bank|payment|transaction|money).*(fraud|scam|unauthori[sz]ed|without my permission)|பண மோசடி|panam mosadi",
    "report": r"\b(report|complaint|which (?:website|portal|option)|file a case|lodge|register a case|where .*file|how .*submit)\b|புகார்|pugaar|pukar|complaint ep",
    "whatsapp": r"whatsapp",
    "instagram": r"instagram",
    "facebook": r"facebook",
    "google": r"google|gmail",
    "microsoft": r"outlook|microsoft|hotmail",
    "phishing": r"phishing|suspicious (?:bank |text )?(?:link|message|email)|சந்தேக.*இணைப்பு",
}
QUESTION = re.compile(
    r"^\s*(?:how|where|what|which|can i|should i|do i|please (?:explain|show)|help me (?:report|recover))\b|\?\s*$|எப்படி|eppadi|epdi",
    re.I,
)
EVIDENCE_NOUN = re.compile(
    r"\b(?:evidence|documents?|proof|screenshots?|attachments?|paperwork|aatharam)\b"
    r"|ஆவண|ஆதார", re.I
)
EVIDENCE_REQUEST = re.compile(
    r"\b(?:what|which)\s+(?:\w+\s+){0,2}(?:evidence|documents?|proof|screenshots?|paperwork)\b"
    r"|\b(?:sollu(?:nga)?|mattum|vendiya)\b|சொல்லு|மட்டும்|என்ன|எவை|வேண்டிய", re.I
)
NEGATED_PHISHING = re.compile(
    r"\b(?:no|not(?: an?)?)\s+phishing(?:\s+(?:email|message|link))?\b"
    r"|\bphishing(?:\s+(?:email|message|link))?\s+(?:illa(?:i)?|kidaiyaadhu|kidayadhu)\b"
    r"|phishing(?:\s+email)?\s+(?:இல்லை|கிடையாது)", re.I
)


PROVIDER_NAMES = r"gmail|google|outlook|hotmail|microsoft|instagram|facebook|whatsapp"
DENIED_PROVIDER = re.compile(
    rf"\b(?:not|no)\s+(?:(?:my|the)\s+)?(?P<before>{PROVIDER_NAMES})\b"
    rf"|\b(?P<after>{PROVIDER_NAMES})\s+(?:illa(?:i)?|kidaiyaadhu|kidayadhu)\b"
    rf"|\b(?P<tamil>{PROVIDER_NAMES})\s+(?:இல்லை|கிடையாது)", re.I
)
ACCOUNT_TOPICS = ("instagram", "facebook", "google", "microsoft", "whatsapp")


def evidence_requested(text):
    return bool(EVIDENCE_NOUN.search(text) and (
        QUESTION.search(text) or REQUEST.search(text.strip()) or EVIDENCE_REQUEST.search(text)
    ))


UNKNOWN = "I do not have verified guidance for that question. Which reporting step or account provider do you need help with?"


# Normalize names only for retrieval. Do not rewrite a stored user statement.
_PROVIDER_ALIASES = {
    "ஜிமெயில்": "gmail", "கூகுள்": "google", "இன்ஸ்டாகிராம்": "instagram",
    "வாட்ஸ்அப்": "whatsapp", "வாட்ஸ் அப்": "whatsapp", "பேஸ்புக்": "facebook",
    "அவுட்லுக்": "outlook", "மைக்ரோசாஃப்ட்": "microsoft",
}
PAYMENT_APP = re.compile(r"\b(?:gpay|google[ -]?pay|phonepe|paytm)\b|கூகுள்\s*பே|ஜி\s*பே|போன்\s*பே|பேடிஎம்", re.I)


def provider_text(text):
    value = PAYMENT_APP.sub("payment app", text.casefold())
    for alias, canonical in _PROVIDER_ALIASES.items():
        value = value.replace(alias, canonical)
    return value


def evidence_and_tracking(text):
    return bool(
        evidence_requested(text)
        and re.search(r"\band\b|\balso\b|மற்றும்|அத்துடன்|aprom|kooda|\?.+\?", text, re.I)
        and not re.search(r"\bonly\b|மட்டும்|mattum", text, re.I)
    )


def topics(text, category=None, platform=None):
    value = provider_text(text)
    classified_text = NEGATED_PHISHING.sub(" ", value)
    denied = {
        next(name for name in m.groups() if name is not None)
        for m in DENIED_PROVIDER.finditer(classified_text)
    }
    classified_text = DENIED_PROVIDER.sub(" ", classified_text)
    matches = [k for k, pattern in INTENTS.items() if re.search(pattern, classified_text)]
    if "track" in matches and evidence_and_tracking(value):
        return ["evidence", "track"]
    if re.search(r"what (?:information|details).*enter", value) or evidence_requested(value):
        return ["evidence"]
    if re.search(r"threat|immediate danger|blackmail|stalk", value):
        return ["danger", "evidence", "report"]
    if re.search(r"ransomware|malware", value):
        return ["malware", "report"]
    if "identity theft" in value and re.search(r"law|legal|section|statute", value):
        return ["identitylaw"]
    if payment_under_deception(value):
        return ["financial", "bank"]
    if mistaken_payment(value):
        return ["mistake"]
    if "track" in matches:
        return ["track"]
    if "mistake" in matches and "financial" not in matches and not suspected_fraud(value):
        return ["mistake"]
    if re.search(
        r"which (?:law|section)|legal advice|punishment|sentence|jurisdiction|how long|deadline|fees?|guarantee",
        value,
    ):
        return []
    if "report" in matches:
        return (["financial", "bank"] if "financial" in matches else []) + [
            "report",
            "evidence",
            "submit",
            "track",
        ]
    if re.search(
        r"recover|hacked|compromis|takeover|locked out|lost access|posting stories|மீட்ப|மீட்க|meetka",
        value,
    ):
        named = [k for k in ACCOUNT_TOPICS if k in matches]
        if named or PAYMENT_APP.search(text):
            return named
        return [
            k for k in ACCOUNT_TOPICS
            if re.search(INTENTS[k], provider_text(str(platform or "")), re.I)
            and not any(re.search(INTENTS[k], name, re.I) for name in denied)
        ]
    if re.search(r"identity theft|impersonating|fake profile|harassment", value):
        return ["evidence", "report"]
    if re.search(r"shopping fraud|fake shop|investment scam|job scam", value):
        return ["financial", "bank", "report"]
    if "financial" in matches:
        return ["financial", "bank"]
    if not matches and category and re.search(r"what .*do|next step", value):
        return {
            "upi_fraud": ["financial", "bank"],
            "financial_fraud": ["financial", "bank"],
            "phishing": ["phishing"],
            "online_harassment": ["danger", "evidence"],
            "fake_website": ["bank", "report"],
        }.get(category, ["report", "evidence"])
    return [k for k in matches if k == "phishing"]


def retrieve(db, query, category=None, platform=None, top_k=6, selected_topics=None):
    record(retrieval=True)
    requested = topics(query, category, platform) if selected_topics is None else selected_topics
    ordered = list(dict.fromkeys(requested))
    if not ordered:
        return []
    with measure("retrieval_ms"):
        stmt = select(Section, Source).join(Source).where(
            Section.topic.in_(ordered),
            Source.active.is_(True),
            Source.verified.between(date.today() - timedelta(days=180), date.today()),
        )
        if "bank" in ordered and payment_under_deception(query):
            # Liability advice for an unauthorized debit need not apply to a
            # transfer made by the user under deception.
            stmt = stmt.where((Section.topic != "bank") | (Source.id != "rbi"))
        if db.get_bind().dialect.name == "postgresql":
            config = literal_column("'simple'")
            vector = func.to_tsvector(config, Section.terms)
            terms = re.findall(r"\w+", query.casefold())[:32]
            # Keep each row's canonical topic separate from other requested
            # topics so an unrelated topic cannot boost its ranking.
            expression = (" | ".join(terms) + " | " if terms else "") + Section.topic
            tsquery = func.to_tsquery(config, expression)
            stmt = stmt.where(vector.op("@@")(tsquery)).order_by(
                func.ts_rank(vector, tsquery).desc()
            )
        rows = db.execute(stmt.order_by(Section.id)).all()
        # Stable priority: matching category, text rank, section ID.
        rows.sort(key=lambda pair: category not in pair[0].categories)
        best = {}
        for chunk, source in rows:
            if approved_url(source.url):
                best.setdefault(chunk.topic, (chunk, source))
        hits = [best[k] for k in ordered if k in best][:max(1, min(top_k, 8))]
    record(sources=[s.id for _, s in hits])
    return hits


REQUEST = re.compile(
    r"^(?:please\s+)?(?:(?:could|would|can) you|i (?:need|want) to (?:report|file|register|lodge|recover|track)|show|tell|guide|help|explain|list|walk me through|steps (?:for|to)|documents (?:required|needed)|(?:file|register|lodge) (?:a |my )?(?:cybercrime )?complaint|track my|recover my)\b|(?:eppadi|epdi|enga (?:report|complaint)|எப்படி|எங்கே|என்ன|எவை)",
    re.I,
)


def guidance(db, text, ctx, collected=None):
    platform = ctx.facts.get("platform")
    only_evidence = evidence_requested(text)
    was_mistake = mistaken_payment(text)
    was_deceived = payment_under_deception(text)
    general = only_evidence or was_mistake or was_deceived or (bool(
        QUESTION.search(text) or REQUEST.search(text.strip())
    ) and not re.match(r"\s*(?:yes|no|actually)", text, re.I))
    ordinary = bool(re.search(r"check .*balance|account balance", text, re.I))
    if ordinary and general and not topics(text):
        record(intent="ordinary_banking")
        return True, [
            "For a balance check, use your bank’s official app or customer service."
        ]
    intents = topics(text, ctx.category, platform.value if platform else None)
    if collected is not None:
        # A compound query may ask for documents and then ask how to track.
        clauses = re.split(r"\?\s*|\s+(?:and|also)\s+(?=(?:how|what|where|which|can|do)\b)",text,flags=re.I)
        if not (was_mistake or was_deceived) and not DENIED_PROVIDER.search(text) and not (only_evidence and re.search(r"\bonly\b|\bmattum\b|மட்டும்", text, re.I)):
            intents = list(dict.fromkeys(topic for clause in clauses for topic in
                           topics(clause, ctx.category, platform.value if platform else None))) or intents
        if not intents and ctx.last_topics and re.search(
            r"more simply|simpler|explain that|what if I (?:do not|don't) have|say that|in (?:tamil|tanglish|english)|adhai|அதை",text,re.I):
            intents = ctx.last_topics
            general = True
        if "report" in intents and re.search(r"where|which (?:site|website|portal)|எங்கே|enga", text, re.I):
            intents = [t for t in intents if t in {"financial","bank","danger","report"} or
                       any(t in topics(clause) and "report" not in topics(clause) for clause in clauses)]
        elif intents == ["report","evidence","submit","track"]:
            intents = ["report","evidence","submit"]
    if general or intents:
        record(intent=intents[0] if intents else "unknown_question")
    if not intents and not general:
        return False, []
    hits = retrieve(db, text, ctx.category, platform.value if platform else None, selected_topics=intents)
    if collected is not None:
        collected.extend(hits)
        if hits:
            ctx.last_topics = [chunk.topic for chunk,_ in hits]
    if not hits:
        return general, [UNKNOWN] if general else []
    parts = []
    tamil = bool(re.search(r"[஀-௿]|pugaar|pukar|eppadi|epdi|aatharam", text, re.I))
    summaries = {
        "report": "இந்தியாவில் இணையக் குற்றம் குறித்து அதிகாரப்பூர்வ இணையதளத்தில் புகார் அளிக்கலாம்.",
        "track": "புகாரின் நிலையை அறிய ஒப்புகை எண்ணை வைத்திருங்கள்.",
        "evidence": "சம்பவத்தின் தேதி, நேரம் மற்றும் கிடைக்கும் ஆதாரங்களைத் தயாராக வைத்திருங்கள்.",
        "financial": "இந்தியாவில் பண மோசடி நடந்தால் உடனே 1930 எண்ணை அழைக்கவும்.",
    }
    for i, (chunk, source) in enumerate(hits, 1):
        body = (
            summaries[chunk.topic] + "\n" + chunk.body
            if tamil and chunk.topic in summaries
            else chunk.body
        )
        parts.append(
            f"{i}. {body}\n{source.publisher} · {source.title} · {chunk.heading} · verified {source.verified}\n{source.url}"
        )
    if tamil:
        parts.insert(
            0,
            "ஆதார இணைப்புகள் கீழே உள்ளன. அதிகாரப்பூர்வ தளத்தில் மட்டும் உங்கள் விவரங்களை உள்ளிடவும். The cited instructions are in English.",
        )
    return general, ["\n\n".join(parts)]
