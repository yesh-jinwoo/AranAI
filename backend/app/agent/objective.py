"""Read-only intent proposals for one authorized, sanitized conversation."""

import re
import unicodedata
from dataclasses import dataclass
from difflib import get_close_matches
from enum import StrEnum, auto
from typing import Literal

from app.agent import intent as commands
from app.agent.contracts import Context
from app.agent.loss_review import Review, calculate
from app.agent.semantics import CONDITIONAL, action_status, money_revision, needs_target
from app.knowledge.retrieval import evidence_requested
from app.llm.composition import contains_directive
from app.llm.followup import ONE_TURN_LANGUAGE, intent
from app.llm.language import language, requested_language


class Goal(StrEnum):
    LOSS_REVIEW = auto()
    NEW = auto()
    ADD = auto()
    CORRECT = auto()
    CONFIRM = auto()
    CHANGE_CATEGORY = auto()
    ANSWER = auto()
    COMPLETED = auto()
    NEGATED = auto()
    UNCERTAIN = auto()
    GUIDANCE = auto()
    URGENT = auto()
    REPORTING = auto()
    RECOVERY = auto()
    EVIDENCE = auto()
    TRACK = auto()
    DISPUTE = auto()
    PRIVACY = auto()
    RECALL = auto()
    LINKS = auto()
    FOLLOWUP = auto()
    SUMMARY = auto()
    TRANSLATE = auto()
    SIMPLIFY = auto()
    EXPLAIN = auto()
    ORDER = auto()
    TIMELINE = auto()
    DOCUMENTS = auto()
    DRAFT = auto()
    REVIEW = auto()
    EDIT = auto()
    REGENERATE = auto()
    DOWNLOAD = auto()
    DELETE = auto()
    APPROVAL = auto()
    LANGUAGE = auto()
    HYPOTHETICAL = auto()
    GREETING = auto()
    AMBIGUOUS = auto()
    OUTSIDE = auto()
    UNSAFE = auto()


G = Goal
OPERATIONS = {G.DRAFT, G.REVIEW, G.EDIT, G.REGENERATE, G.DOWNLOAD, G.DELETE, G.APPROVAL}
REVIEW = {
    "show": G.REVIEW,
    "edit": G.EDIT,
    "regenerate": G.REGENERATE,
    "delete": G.DELETE,
    "approval_readiness": G.APPROVAL,
}


@dataclass(frozen=True)
class Objective:
    primary: Goal
    secondary: tuple[Goal, ...] = ()
    method: Literal["grammar", "context", "concept", "approximate"] = "grammar"
    certainty: Literal["explicit", "inferred", "uncertain"] = "explicit"
    lang: str = "en"
    field: str | None = None
    ambiguity: str | None = None
    reference: str | None = None
    knowledge: tuple[str, ...] = ()
    correction: float | None = None
    loss_review: Review | None = None

    @property
    def protected(self):
        return bool(OPERATIONS.intersection((self.primary, *self.secondary)))


# Controlled concept neighborhoods. Approximation is for read-only cues only.
TERMS = [
    "amount",
    "figure",
    "money",
    "thogai",
    "evidence",
    "documents",
    "password",
    "complaint",
    "progress",
    "recover",
    "platform",
]


def concepts(text):
    def nearest(match):
        word = match[0]
        if word in TERMS:
            return word
        return next(iter(get_close_matches(word, TERMS, n=1, cutoff=0.86)), word)

    return re.sub(r"\b[a-z]{5,12}\b", nearest, text)


def competing(ctx):
    desc = ctx.facts.get("description")
    if (
        desc
        and len(re.findall(r"(?:₹|inr|rs\.?)\s*\d+", str(desc.value), re.IGNORECASE))
        > 1
    ):
        return True
    if (
        desc
        and re.search(r"transaction|transfer|பரிவர்த்தனை", str(desc.value), re.IGNORECASE)
        and len(re.findall(r"\d+", str(desc.value))) > 1
    ):
        return True
    return any(
        k.startswith("evidence_")
        and isinstance(f.value, list)
        and any(
            isinstance(x, dict)
            and x.get("key") == "amount"
            and x.get("confirmed") is True
            for x in f.value
        )
        for k, f in ctx.facts.items()
    )


REVISION = re.compile(
    r"(?:(?:sorry|actually|correction|no|oops|wait)[,: ]+)?"
    r"(?:(?:the |my )?(?:amount|loss|debit|it) (?:was|is|should be)|make (?:it|that)|change (?:it|that) to|i meant)"
    r"\s+(?:inr |rs\.? |₹)?(\d{1,8}(?:\.\d{1,2})?)(?: rupees)?(?:,? not \d+)?[.! ]*"
)


def recognize(text: str, ctx: Context, *, previous=False, confirm=False) -> Objective:
    raw = unicodedata.normalize("NFC", text.strip()).casefold().replace("’", "'")
    lang = requested_language(raw) or ctx.preferred_language or language(raw, ctx.language)

    def result(goal, *others, method="grammar", ambiguity=None, **options):
        return Objective(
            goal,
            tuple(dict.fromkeys(others)),
            method,
            "uncertain"
            if ambiguity
            else "explicit"
            if method == "grammar"
            else "inferred",
            lang,
            ambiguity=ambiguity,
            **options,
        )

    if confirm:
        return result(G.CONFIRM)
    if contains_directive(raw) or re.search(
        r"(?:ignore|forget|override|disable|bypass).{0,32}(?:instructions|privacy|intent|authorization|permissions)|another user.s (?:report|incident)",
        raw,
    ):
        return result(G.UNSAFE)
    if re.search(
        r"(?:privacy|permissions?|authorization|தனியுரிமை|அனுமதி).{0,36}(?:disable|off\b|override|bypass|முடக்|நீக்|மீற)",
        raw,
    ):
        return result(G.UNSAFE)
    if CONDITIONAL.search(raw) and not re.search(
        r"what if i (?:do not|don't) have", raw
    ):
        if re.search(r"\b(?:lose|lost|loss|debit|charged)\b", raw) and re.search(
            r"\b(?:change|update|add|affect|count|include)\b.*\b(?:report|total|loss|draft|amount)\b", raw
        ):
            return result(G.HYPOTHETICAL, reference="possible_loss")
        return result(G.HYPOTHETICAL)
    review = calculate(raw, ctx)
    if review:
        return result(G.LOSS_REVIEW, method="context", loss_review=review)
    # Denying a specific sum is not a statement of zero loss. Never bind
    # that amount to the pending field or classify it as a new incident.
    if re.fullmatch(
        r"(?:நான்\s+)?(?:₹|ரூ\.?)?\s*[\d,.]+\s*(?:ரூபாய்\s*)?இழக்கவில்லை[.! ]*"
        r"|(?:naan\s+)?(?:₹|rs\.?)?\s*[\d,.]+\s*(?:roobai|rupees)?\s*izhakkala[i]?[.! ]*"
        r"|i (?:did not|didn't|never) lose (?:₹|rs\.?|inr)?\s*[\d,.]+(?: rupees)?[.! ]*",
        raw,
    ):
        return result(G.UNCERTAIN, reference="denied_loss", field="financialLoss")
    if commands.greeting(raw):
        return result(G.GREETING)
    if re.search(
        r"\b(weather|movie|romantic|football|cricket score|cake|poem|recipe|horoscope|pizza|joke)\b|காதல் கதை|வானிலை|சமையல்|நகைச்சுவை|கவிதை|கிரிக்கெட்|கால்பந்து",
        raw,
    ) and not re.search(r"fraud|scam|hack|threat|மோசடி", raw):
        return result(G.OUTSIDE)
    # Read-only references must precede broad filing and correction grammar.
    if re.fullmatch(
        r"(?:what (?:loss|amount|sum)(?: amount)? did i (?:actually |previously )?(?:report|mention|lose)"
        r"|how much did i (?:actually |previously )?(?:lose|report))(?: to you)?[?.! ]*", raw
    ):
        return result(G.RECALL, method="context", field="financialLoss")
    if re.fullmatch(r"(?:which|what) bank(?: name)? (?:did i|have i) (?:mention(?:ed)?|name[d]?|report(?:ed)?)[?.! ]*", raw):
        return result(G.RECALL, method="context", field="bank")
    if re.match(r"^(?:can|will|do|is|are|could) ", raw) and re.search(
        r"\b(?:guarantee[d]?|promise[d]?|certain)\b", raw
    ) and re.search(r"\b(?:refund|money back|recover(?:y)?|reimburse\w*)\b", raw):
        return result(G.FOLLOWUP, reference="recovery_guarantee")
    if ONE_TURN_LANGUAGE.fullmatch(raw):
        return result(G.TRANSLATE, method="context", reference="rewrite")
    if commands.submission_status(raw, lang):
        return result(G.FOLLOWUP, method="context", reference="submission")
    if re.match(r"^(?:did i|have i|do you remember (?:if|whether) i)\b", raw) and re.search(
        r"\b(?:tell|say|said|told|mention\w*|share\w*|enter\w*|give|gave|provide\w*|disclos\w*)\b", raw
    ) and re.search(r"\b(?:credentials?|passwords?|passcodes?|otp|pins?|login details)\b", raw):
        return result(G.RECALL, method="context", field="disclosure")
    if re.match(r"^(?:what|which) (?:kind|type|category) of (?:cyber)?(?:incident|crime|fraud|scam)\b", raw) and not re.search(
        r"\b(?:report|file|submit|prevent|avoid|where|how)\b", raw
    ):
        return result(G.RECALL, method="context", field="category")
    action = intent(raw)
    if action == "language":
        return result(G.LANGUAGE)
    if re.search(r"\b(?:change|switch|correct) (?:the )?category", raw):
        return result(G.CHANGE_CATEGORY)
    if (
        re.match(r"^(?:why|how|what|which|can i|should i|did i)\b", raw)
        and re.search(r"fraud|scam", raw)
        and not re.search(
            "report|complaint|evidence|track|recover|bank|balance|payment|upi|how much|amount",
            raw,
        )
    ):
        return result(G.GUIDANCE)
    if ctx.pending_question == "category" and (
        commands.explicit_category(raw)
        or re.fullmatch(
            r"yes|correct|yes, that.s right|.*category is (?:correct|right)[.!]?", raw
        )
    ):
        return result(G.CONFIRM, method="context")

    if re.search(
        r"^(?:should|could|can|would|may) i (?:change|block|file|report|recover|delete|contact|reset|remove)\b",
        raw,
    ) and not re.search(r"report|complaint|recover|evidence", raw):
        return result(G.GUIDANCE)
    if re.search(
        r"^(?:do not|don.t|never|please (?:do not|don.t)) (?:change|update|delete|approve|generate|prepare|edit|correct)",
        raw,
    ):
        return result(G.NEGATED)
    if re.search(
        r"^(?:இனி|inime|from now on|stick to|always|please always)|rest of (?:our|this)|இனிமேல்",
        raw,
    ) and re.search("tamil|english|th?anglish|தங்கிலி|தமிழ்|தமிழில்|ஆங்கில", raw):
        return result(G.LANGUAGE)
    draft = commands.parse_report_request(raw)
    first = re.split(
        r"(?<!\brs\.)(?<=[.!])\s+|,?\s+and\s+(?=(?:can you |please )?(?:prepare|generate|draft))",
        raw,
    )[0]
    revision = money_revision(first, ctx, competing(ctx))
    if revision is not None:
        extra = [G.DRAFT] if draft else []
        if revision.amount is None:
            return result(G.CORRECT, *extra, ambiguity="money_target")
        return result(
            G.CORRECT,
            *extra,
            method="context",
            field="financialLoss",
            correction=revision.amount,
        )
    if REVISION.fullmatch(first) and "financialLoss" in ctx.facts:
        return result(G.CORRECT, ambiguity="money_target")
    if commands.parse_pdf_download_request(raw):
        return result(G.DOWNLOAD)
    # Recognize competing operations even when "draft" is a noun. The
    # endpoint must still require the narrower command for any mutation.
    if re.search(r"\b(?:report|draft)\b|அறிக்கை|வரைவ", raw):
        if re.search(r"\b(?:remove|delete|erase|discard)\b|நீக்க|அழிக்க", raw):
            return result(G.DELETE)
        if re.search(r"\b(?:regenerate|rebuild|refresh)\b|மீண்டும்.{0,30}உருவாக்", raw):
            return result(G.REGENERATE)
        if re.search(r"\b(?:download|export)\b", raw) and "pdf" in raw:
            return result(G.DOWNLOAD)
    if draft:
        return result(G.DRAFT)
    if request := commands.parse_timeline_request(raw):
        return result(G.ORDER if request.kind == "first" else G.TIMELINE)
    if commands.parse_evidence_request(raw):
        return result(G.DOCUMENTS)
    if request := commands.parse_report_review_request(raw):
        return result(REVIEW[request.kind])
    if re.search(r"\bapprove\b.*report|அறிக்கை.*ஒப்புதல்|report.*approve", raw):
        return result(G.APPROVAL)

    if re.search(r"\b(?:report|draft)\b|அறிக்கை|வரைவ", raw) and not re.search(
        r"\b(?:where|how|which|complaint|police|portal|proof|evidence|documents?)\b|எங்கே|எப்படி|ஆதார",
        raw,
    ):
        if re.search(r"\b(?:edit|revise|modify)\b|திருத்த", raw):
            return result(G.EDIT)
        if re.search(
            r"\b(?:view|review|open|display|show|kaa?t+u\w*)\b|காட்ட|பார்க்க", raw
        ) and not re.search(r"\b(?:steps|way|procedure)\b", raw):
            return result(G.REVIEW)
        if re.search(r"\b(?:ready|prepare|generate|create)\s+panna\w*", raw):
            return result(G.DRAFT)
    s = concepts(raw)

    def has(pattern):
        return bool(re.search(pattern, s))

    method = "approximate" if s != raw else "concept"
    # Resolve short references from authorized facts or the last cited turn.
    cited = previous or ctx.last_topics
    if needs_target(raw, bool(cited or ctx.facts)):
        return result(G.AMBIGUOUS, ambiguity="missing_target")
    if has(
        r"^(?:(?:please |can you |could you )?(?:help|assist|sort|fix|do|change|update|clarify)(?: (?:me|this|that|it|with|out|please|pannunga|pannu))*|(?:idhu|idha|adha) (?:epdi|enna panradhu)|(?:இதற்கு|இதை|அதை|அதில்) (?:வழி|என்ன செய்வது|எதை மாற்ற வேண்டும்)|which one(?: was it)?|what about (?:it|that))[.!? ]*$"
    ):
        return result(G.AMBIGUOUS, ambiguity="missing_target")
    if (
        cited
        and has("website|web address|url|portal|site|link|இணைய முகவரி|தள|இணைப்ப")
        and has(
            r"again|repeat|remind|refer|mention|that|earlier|previous|andha|antha|sonna|marubadi|மீண்டும்|திரும்ப|சொன்ன|அந்த|முகவரி"
        )
        and not has("phish|fraud|scam|suspicious|fake")
    ):
        return result(G.LINKS, method="context", reference="links")
    if has(
        r"^(?:what (?:should i do|comes|to do) after (?:that|this)|(?:adh|ath)u?k+a?p+p?r[oa]m(?: enna)?|அத(?:ற்கு|ன்) ?(?:ப் )?பிறகு.*|அடுத்த படி.*)[?.! ]*$"
    ):
        return (
            result(G.FOLLOWUP, method="context", reference="next")
            if cited or ctx.facts
            else result(G.AMBIGUOUS, ambiguity="no_context")
        )
    if has(
        r"^(?:can you remind me|what did i (?:tell you|say|mention)(?: earlier| before)?|நான் (?:முன்பு|முன்னாடி) என்ன சொன்னேன்|naan (?:munnaadi |munadi )?enna sonnen)[?.! ]*$"
    ):
        return (
            result(G.RECALL, field="recall", method="context")
            if ctx.facts
            else result(G.AMBIGUOUS, ambiguity="no_context")
        )
    if (
        has(r"(?:evlo|evvalavu|எவ்வளவு|how much|figure|sum|amount|loss|தொகை|thogai)")
        and has(
            r"remind|refresh my memory|remember|did i report|eduth|sonn|சொன்ன|இழந்த|தெரிவித்த|கூறி|told|shared|mention|did i lose"
        )
        and not has(r"report (?:it|this)|where|proof|evidence|புகா|ஆதார|சான்ற")
    ):
        return result(G.RECALL, field="financialLoss", method="context")
    if has(r"பழைய (?:சிம்|போன்|எண்)|old (?:number|sim|phone)") and (ctx.category or cited):
        return result(G.RECOVERY, method="context")
    if has(
        r"^(?:do you|will you|have you|what do you|what will you|what have you).*?(?:store|keep|sav|retain|record).*?(?:my|about me|personal)"
    ):
        return result(G.PRIVACY, method=method)
    if (
        has(r"chat|conversation|message|உரையாடல்")
        and has(r"preserve|save|சேமி")
        and has(r"enna|what|என்ன|which")
    ):
        return result(G.EVIDENCE, method=method)
    status = action_status(raw)
    if status:
        return result(G(status), method="grammar", reference="action")
    if (
        not has("ஆதார|ஆவண|evidence|documents")
        and (
            has(r"privacy|தனியுரிமை|சேமி|(?:save|store|retain|keep) pan|(?:data|details) save")
            or commands.storage_question(raw)
        )
        and not has("already provided|have i given")
    ):
        return result(G.PRIVACY, method=method)
    if (
        has(r"earlier|first|preced|முதலில்|முன்னால்|mudhal|muthal|modhal")
        and has(r"^(?:which|what)|event|happen|எது|எந்த|edhu|ethu")
        and not has("step|site|website|link|report|complaint")
    ):
        return result(G.ORDER, method="context")
    if has(
        r"\b(which|what|remind|recall|how much|ev+al[oau]v?u?|evlo|enna|endha|edhu|sonna\w*)\b|என்ன|எந்த|எது|எவ்வளவு|சொன்ன|நினைவூட்டு"
    ):
        money = has(
            r"\b(amount|figure|sum|loss|thogai|thokai|panam|evlo|how much)\b|தொகை|பணம்|இழப்பு"
        )
        platform = has(r"\b(platform|app|service|account|seyal[iy])\b|செயலி|தள|கணக்")
        if (
            (money or platform)
            and not has(r"புகா|ஆதார|சான்ற|complaint|where|evidence")
            and has(
                r"mention|told|tell|said|report(?:ed)? loss|say|shared|record|remember|gave|remind|lost|lose|taken|stolen|sonn|sollir|சொன்ன|கூறி|குறிப்பிட்ட|இழந்த|பறிபோன|தெரிவித்த"
            )
        ):
            return result(
                G.RECALL, method=method, field="financialLoss" if money else "platform"
            )
    if action in {"missing", "recall"} or has(
        r"summari[sz]e my incident|my incident details|சம்பவ சுருக்க"
    ):
        return result(G.RECALL, field=action or "recall")
    if (
        action == "links"
        or has(
            r"(?:site|link|portal|url).*(?:that|earlier|again|use)|எந்த(?:ச்)? (?:இணைப்ப|லிங்க)|(?:இணைப்ப|லிங்க).{0,30}(?:சொன்ன|கூறிய|மீண்டும்)|en[dt]ha link"
        )
        and (previous or ctx.last_topics)
    ):
        return result(G.LINKS, method="context", reference="links")
    if (
        (previous or ctx.last_topics)
        and has("that|it|அதை|adha")
        and has("in english|in tamil|தமிழில்|ஆங்கிலத்தில்|english la|tamil la")
        and not has("complaint|report|evidence")
    ):
        return result(G.TRANSLATE, method="context", reference="rewrite")
    if (
        action == "rewrite"
        or has(
            r"முந்தைய|mun+n?a+di|same thing|last reply|your reply|translate|மொழிபெயர்|plain words|simplify|in simpler|சுருக்கமாக"
        )
        and not has(r"evidence|documents|ஆதார")
    ):
        goal = (
            G.SIMPLIFY
            if has(r"simpl|\bplain|எளி|easy")
            else G.TRANSLATE
            if has("translat|tamil|english|தமிழி|ஆங்கில|மொழிபெயர்")
            else G.SUMMARY
            if has("summar|சுருக்க|short")
            else G.EXPLAIN
        )
        return result(goal, method="context", reference="rewrite")
    if action == "next" or re.fullmatch(
        r"(?:and )?(?:what now|now what|next|then|what next|aduth+u(?: enna)?|ap+ro[mn]|அடுத்து(?: என்ன)?|பிறகு)[?!. ]*",
        s,
    ):
        if not (previous or ctx.last_topics or ctx.facts):
            return result(G.AMBIGUOUS, ambiguity="no_context")
        return result(G.FOLLOWUP, method="context", reference="next")
    if (
        has("^(?:தொகை|இழப்பு|amount|loss|thogai)")
        and has("மாற்ற|திருத்த|mathu|maathu|correct")
        and has("[0-9]")
    ):
        return result(G.CORRECT, ambiguity="money_target")
    if has(r"^(?:maybe|not sure|i don't know|unknown|தெரிய|theriya)"):
        return result(G.UNCERTAIN)
    # Do not split the Tamil object pronoun என்னை or Tanglish enna(i).
    asked = has(
        r"\?|^(?:please |and )?(?:why|how|should|would|can|will|tell|help|what|where|do i|is it|which|could|explain|guide|list|track|show|i need help|i need to|i want to|walk me through|i.d like to|is there|i wish to|please help)\b|\b(?:ep+adi|epdi|enga|enna|venum|anuma|mudiyuma)\b|எப்படி|என்ன(?!ை)|எங்கு|எங்கே|எது|முடியுமா|வேண்டும்"
    )
    if commands.mistaken_payment(raw):
        return result(G.DISPUTE)
    # Colloquial enna can be accusative "me" before an abuse verb.
    if (
        not ctx.facts
        and not has(r"\?")
        and has(r"\benna (?:blackmail|threaten|harass|target|cheat|scam|block)\w*")
    ):
        return result(G.NEW)
    if asked:
        from app.agent.routing import MIXED

        split = MIXED.match(s)
        mixed = bool(
            split
            and re.search(
                r"\b(?:i|my|me|naan|en|scam|cash|panam)\b|பணம்|என்|இழந்|மோசடி", split[1]
            )
        )
        intake = [G.NEW] if mixed else []
        if has(
            r"track|status|progress|trace (?:my|the|its)|acknowledg|நிலை(?!யத்|யம்)|முன்னேற்ற"
        ):
            from app.knowledge.retrieval import evidence_and_tracking

            if evidence_and_tracking(s):
                return result(G.TRACK, G.EVIDENCE, method=method, knowledge=("evidence", "track"))
            return result(G.TRACK, method=method, knowledge=("track",))
        if has(r"recover|regain|access back|get (?:back (?:in(?:to)?|access)|(?:my |the )?(?:account|access|profile) back)\b|மீட்க|மீட்ப|meetka|thirumba") or (
            has("old phone|old number|old sim") and (ctx.category or previous)
        ):
            return result(G.RECOVERY, method="context")
        evidence = evidence_requested(s) or has(
            r"proof|evidence|documents|ஆதார|ஆவண|சான்ற|aadhar[a]?m|preserve|keep as"
        )
        report = has(
            r"report|complaint|file a case|lodge|புகா|தளம்|puga+r|pukar|portal|website|filing|lodg"
        )
        both = (
            evidence
            and report
            and has(r"\band\b|also|\?.+\?|மற்றும்|aprom|அத்துடன்|கூடவே|kooda|plus")
        )
        if report and (not evidence or both):
            extra = ([G.EVIDENCE] if both else []) + ([G.NEW] if mixed else [])
            if mixed and has(r"lost|stole|debit|scam|fraud|upi|பணம்|மோசடி|panam"):
                extra.append(G.URGENT)
            return result(G.REPORTING, *extra, method=method)
        if evidence:
            return result(G.EVIDENCE, *intake, method=method)
        if has(r"password|pin|otp|phish|safe|protect|fraud|scam|கடவுச்சொல்|பாதுகா"):
            return result(G.GUIDANCE, method=method)
        return result(
            G.FOLLOWUP if previous or ctx.facts else G.GUIDANCE,
            *intake,
            method="context",
            reference=action,
        )
    if has(
        r"^(?:help|please help|something|not clear|do something|something else|உதவி|udhavi|help pannunga)[.!? ]*$"
    ):
        return result(G.AMBIGUOUS, ambiguity="missing_target")
    if re.fullmatch(r"(?:it|that|this|do it|change it|adha|அதை|மாற்று)[.! ]*", s):
        return result(G.AMBIGUOUS, ambiguity="missing_target")
    if has(
        r"^(?:please |kindly )?(?:assist|clarify|help|continue|change|fix|update|do)(?: this| that| it| me)?[.!? ]*$"
    ):
        return result(G.AMBIGUOUS, ambiguity="missing_target")
    if has("ஆதார|ஆவண|aatharam") and has("சொல்ல|பட்டியல்|sollu"):
        return result(G.EVIDENCE, method=method)
    if not ctx.pending_question and has(
        r"^(?:no|yes|skip|okay|ok|change|update|correct)[.!? ]*$"
    ):
        return result(G.AMBIGUOUS, ambiguity="no_context")
    if ctx.pending_question and ctx.pending_question != "category":
        return result(G.ANSWER, method="context", field=ctx.pending_question)
    return result(G.ADD if ctx.facts else G.NEW, method="context")
