"""Read-only reference resolution inside an authorized incident.

Rebuild referents from current facts. Only controlled focus labels and the
incident revision go to the assistant turn metadata, never copied fact values.
"""

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.agent.contracts import AnswerStatus
from app.agent.detector import CATEGORIES
from app.agent.objective import G
from app.agent.semantics import CONDITIONAL
from app.documents.fields import normalized
from app.llm.composition import contains_directive
from app.llm.followup import FIELD_LABELS, ONE_TURN_LANGUAGE, display_value
from app.llm.language import requested_language
from app.llm.memory import confirmed, projection


class Entity(StrEnum):
    CATEGORY = "category"
    LOSS = "financialLoss"
    PAYMENT = "transaction"
    RECEIPT = "receipt"
    PLATFORM = "platform"
    DATE = "occurredAt"
    TIME = "timeApprox"
    ACTIONS = "actionsTaken"


@dataclass(frozen=True)
class Referent:
    field: Entity
    entity: str
    source_turn: str
    status: str
    revision: int
    display: str


@dataclass(frozen=True)
class Resolution:
    text: str
    focus: str
    status: str
    clarification: bool = False
    entity: str = ""


LABELS = {
    **FIELD_LABELS,
    Entity.PAYMENT: (
        "Transaction you described",
        "நீங்கள் குறிப்பிட்ட பரிவர்த்தனை",
        "Neenga sonna transaction",
    ),
    Entity.RECEIPT: (
        "Confirmed receipt",
        "உறுதிப்படுத்திய ரசீது",
        "Confirm panna receipt",
    ),
}
MONEY = {Entity.LOSS, Entity.PAYMENT, Entity.RECEIPT}
PAYMENT = re.compile(
    r"(?:\b(?:transaction|transfer|payment)(?: amount)?(?: was| of| is)?|பரிவர்த்தனை(?:த்? தொகை)?)\s*[:=]?\s*(?:₹|INR\b|Rs\.?)\s*(\d{1,3}(?:,\d{3})+|\d{1,8})(?:\.(\d{1,2}))?(?!\w|[.,]\d)",
    re.IGNORECASE,
)


def referents(ctx, item):
    """Document proposals never enter this index. Recheck the live attachment."""
    if ctx.category in CATEGORIES:
        f = ctx.facts.get("category")
        yield Referent(
            Entity.CATEGORY,
            ctx.category,
            f.source_message_id if f else "",
            "confirmed" if ctx.category_confirmed else "tentative",
            item.version,
            CATEGORIES[ctx.category],
        )
    for key in (Entity.LOSS, Entity.PLATFORM, Entity.DATE, Entity.TIME, Entity.ACTIONS):
        f = ctx.facts.get(key)
        if not f or f.status != AnswerStatus.PROVIDED or f.value is None:
            continue
        value = f.value
        if key == Entity.LOSS:
            if (
                not isinstance(value, dict)
                or value.get("currency") != "INR"
                or type(value.get("amount")) not in (float, int)
            ):
                continue
            value = f"INR {value['amount']:.2f}"
        elif key == Entity.ACTIONS and isinstance(value, list):
            value = " · ".join(filter(None, (projection(str(v)) for v in value[-5:])))
        elif key == Entity.DATE and key in confirmed(ctx):
            # The generic projection masks long digit sequences, including ISO dates.
            value = confirmed(ctx)[key]
        elif isinstance(value, str):
            value = projection(value)
        else:
            continue
        if value:
            yield Referent(
                key, key.value, f.source_message_id, "reported", item.version, value
            )
    desc = ctx.facts.get("description")
    if desc and desc.status == AnswerStatus.PROVIDED and isinstance(desc.value, str):
        s = desc.value
        if (
            not contains_directive(s)
            and not CONDITIONAL.search(s.casefold())
            and not re.search(
                r"\?|\b(?:not|never|might|would|requested|proposed|hypothetical|if)\b|இல்லை",
                s,
                re.IGNORECASE,
            )
        ):
            for i, m in enumerate(PAYMENT.finditer(s), 1):
                amount = Decimal(m[1].replace(",", "") + "." + (m[2] or "00"))
                yield Referent(
                    Entity.PAYMENT,
                    str(i),
                    desc.source_message_id,
                    "reported",
                    item.version,
                    f"INR {amount:.2f}",
                )
    for doc in item.evidence:
        fact = ctx.facts.get("evidence_" + doc.id.hex)
        if (
            not fact
            or fact.status != AnswerStatus.PROVIDED
            or not isinstance(fact.value, list)
        ):
            continue
        for field in (doc.analysis or {}).get("fields", []):
            if (
                field.get("confirmed") is not True
                or field.get("key") != "amount"
                or field not in fact.value
            ):
                continue
            try:
                amount = Decimal(normalized("amount", str(field.get("value"))))
            except ValueError:
                continue
            yield Referent(
                Entity.RECEIPT,
                doc.reference_code or "",
                fact.source_message_id,
                "confirmed",
                item.version,
                f"INR {amount:.2f}",
            )


ASK = re.compile(
    r"\?|^(?:and |so |please )?(?:what|which|when|how much|remind|repeat|recall|tell me|show me|did i|can you|could you|was it|is that|read back)\b|என்ன|எது|எந்த|எவ்வளவு|மீண்டும்|சொல்ல|நினைவூட்டு|\b(?:enna|edhu|endha|evlo|evvalavu|evvalo|evalo|sollu\w*|marubadi)\b"
)
MONEY_WORD = re.compile(
    r"\b(?:amount|sum|figure|thogai|evlo|evvalavu|evvalo|evalo|how much|loss|izhappu|nashtam)\b|தொகை|இழப்|நஷ்ட|எவ்வளவு"
)
KINDS = {
    Entity.CATEGORY: r"\bcategory\b|சம்பவ வகை",
    Entity.RECEIPT: r"\b(?:receipts?|invoice|attachment|evid-\d+|document)\b|ரசீ|ஆவண",
    Entity.PAYMENT: r"\b(?:transaction|transfer|payment|txn)\b|பரிவர்த்தனை",
    Entity.LOSS: r"\b(?:loss|lose|lost|izhappu|nashtam)\b|இழப்|இழந்த|நஷ்ட",
    Entity.PLATFORM: r"\b(?:platform|app|service)\b|செயலி|தளம்",
    Entity.DATE: r"\b(?:date|day|thethi)\b|தேதி",
    Entity.TIME: r"\b(?:time|neram)\b|நேரம்",
    Entity.ACTIONS: r"actions? (?:i|did|have|already|taken)|(?:i|we) (?:already )?(?:do|done|taken) so far|steps? (?:did|have) i|நடவடிக்கை|enna (?:senjen|pannen)",
}
REPEAT = re.compile(
    r"^(?:(?:please|can you|could you|and|just|once more) )*(?:repeat|say|read back|remind me of|tell me|what was|which was|how much was) (?:that|it|the same|the last)(?: one| number| amount| figure| detail| again| please| once more)*[.!? ]*$|^(?:அதை|அதே|adha|atha).*(?:மீண்டும்|திரும்ப|marubadi|thirumba|again)"
)
OTHER = re.compile(r"\b(?:other|second one|remaining one|innoru|matha)\b|மற்ற|இன்னொரு")
EXCLUDE = re.compile(
    r"\b(?:should|need|where|how do|how can|recover|reporting|file|proof|prepare|track|safe|security|password|otp|pin|card number|account number|reference number|phone number|helpline|website|portal|url|link|privacy|policy|submit|delete|approve)\b|புகார்|வேண்ட|இணைய|ஆதாரம்|எப்படி|epdi|enga\b"
)


def resolve(text, goal, ctx, item, previous):
    """Resolve read requests only. No inference, permission or mutation here."""
    # Re-render the same live fact for a translation, never translate stale prose.
    translate_focus = (
        goal.primary == G.TRANSLATE
        and previous.get("focus")
        and requested_language(text)
        and ONE_TURN_LANGUAGE.fullmatch(text.strip())
    )
    if (
        (goal.primary == G.TRANSLATE and not translate_focus)
        or (
            goal.primary == G.DOCUMENTS
            and not re.search(r"evid-\d+", text, re.IGNORECASE)
        )
        or goal.protected
        or goal.primary
        in {
            G.UNSAFE,
            G.URGENT,
            G.DISPUTE,
            G.PRIVACY,
            G.HYPOTHETICAL,
            G.OUTSIDE,
            G.CONFIRM,
            G.CHANGE_CATEGORY,
            G.CORRECT,
            G.LANGUAGE,
            G.ORDER,
            G.TRACK,
            G.LINKS,
            G.REPORTING,
            G.RECOVERY,
            G.COMPLETED,
            G.NEGATED,
        }
    ):
        return None
    s = text.strip().casefold()
    ordinal = (
        previous.get("reference_status") == "ambiguous"
        and previous.get("incident_revision") == item.version
        and re.fullmatch(
            r"(?:the )?(first|second) (?:transaction|payment|transfer)(?: amount)?[.!? ]*",
            s,
        )
    )
    selecting = ordinal or (
        previous.get("reference_status") == "ambiguous"
        and previous.get("incident_revision") == item.version
        and re.fullmatch(
            r"(?:(?:the|my|i meant|i mean) )?(?:loss|transaction|transfer|payment|receipt|invoice|இழப்பு|பரிவர்த்தனை|ரசீது|izhappu)(?: amount| one| please| தான்| dhaan)*[.! ]*",
            s,
        )
    )
    if (
        contains_directive(s)
        or not (ASK.search(s) or selecting or translate_focus)
        or EXCLUDE.search(s)
        or goal.secondary
    ):
        return None
    lang = {"ta": 1, "ta-Latn": 2}.get(goal.lang, 0)
    # Explicitly referencing a previous figure can cross intervening topics.
    # Bare pronouns bind only to the immediately preceding answer.
    same = previous.get("incident_revision") == item.version
    focus = previous.get("focus") if same else None
    repeat = translate_focus or REPEAT.search(s)
    other = OTHER.search(s) if not ordinal else None
    changed = re.search(
        r"what (?:did i|have i|was) (?:last )?(?:correct|change|update)|latest correction|எதை.*திருத்த|enna.*thiruth",
        s,
    )
    targets = {k for k, pattern in KINDS.items() if re.search(pattern, s)}
    category_query = goal.primary == G.RECALL and goal.field == "category"
    if category_query and not ctx.category:
        return None
    if category_query:
        targets = {Entity.CATEGORY}
    money = bool(MONEY_WORD.search(s) or selecting or (repeat and "number" in s))
    if Entity.RECEIPT in targets and "transaction receipt" in s:
        targets.discard(Entity.PAYMENT)
    if not selecting and re.search(r"\d", s) and not re.search(r"\bevid-\d+\b", s):
        return None
    if (
        re.search(
            r"\b(?:recent|previous|earlier|latest|last) (?:payment|transfer|transaction)\b",
            s,
        )
        and not money
    ):
        return None
    if not (repeat or changed or money or targets or (other and focus in MONEY)):
        return None
    if repeat and not previous.get("focus") and not money and not other:
        return None
    if (
        not money
        and not repeat
        and not changed
        and not other
        and not category_query
        and Entity.ACTIONS not in targets
        and not re.search(
            r"mention|talking about|referring to|said|gave|tell|report|shared|record|remind|told|my |suggest|propos|confirm|நான்|சொன்ன|sonna|sonnen|enoda|ennoda",
            s,
        )
    ):
        return None
    if (
        targets & {Entity.PAYMENT, Entity.RECEIPT}
        and not money
        and not (other or repeat)
    ):
        return None
    if not (
        ctx.facts or ctx.category or previous.get("focus") or Entity.RECEIPT in targets
        or (same and money and previous.get("reference_status") == "denied")
    ):
        return None

    refs = list(referents(ctx, item))
    if (
        money
        and not targets
        and re.search(r"\b(?:last|previous|earlier) (?:sum|amount|figure|number)\b", s)
        and focus in MONEY
    ):
        repeat = True
    if changed:
        targets = {key for key in Entity if key.value in ctx.corrected_fields}
        if re.search(r"\b(?:last|latest)\b", s) and ctx.corrected_fields:
            targets.intersection_update(ctx.corrected_fields[-1:])
        candidates = [r for r in refs if r.field in targets]
    elif other or repeat:
        ident = previous.get("focus_entity")
        candidates = [
            r
            for r in refs
            if r.field == focus
            and (not ident or r.entity == ident)
            and (not money or r.field in MONEY)
        ]
        if other:
            candidates = (
                [
                    r
                    for r in refs
                    if r.field in MONEY
                    and (r.field != focus or (ident and r.entity != ident))
                ]
                if focus in MONEY
                else []
            )
    else:
        if money and not targets:
            targets = MONEY
        candidates = [r for r in refs if r.field in targets]
    code = re.search(r"\bevid-\d+\b", s)
    if code:
        candidates = [r for r in candidates if r.entity.casefold() == code[0]]
    if len(candidates) > 1 and all(r.field == Entity.PAYMENT for r in candidates):
        if re.search(r"\bfirst\b|முதல்|mudhal", s):
            candidates = candidates[:1]
        elif re.search(r"\bsecond\b|இரண்டா|rendaavadhu", s):
            candidates = candidates[1:2]
    if not candidates:
        if repeat or other:
            prompt = (
                "Which current detail do you mean?",
                "தற்போதைய எந்த விவரத்தைக் குறிப்பிடுகிறீர்கள்?",
                "Ippo endha detail pathi kekkureenga?",
            )
        elif targets == {Entity.RECEIPT}:
            prompt = (
                "I have no confirmed receipt amount for that reference. Review the attachment first.",
                "உறுதிப்படுத்திய ரசீது தொகை இல்லை. முதலில் ஆவணத்தைச் சரிபாருங்கள்.",
                "Receipt amount confirm aagala. Attachment check pannunga.",
            )
        else:
            prompt = (
                "I have no current recorded value for that detail.",
                "அந்த விவரம் தற்போது பதிவாகவில்லை.",
                "Andha detail ippo record aagala.",
            )
        return Resolution(prompt[lang], "", "unresolved", True)
    if (
        len(candidates) > 1
        and not changed
        and not re.search(r"\bboth\b|இரண்டும்|rendum", s)
    ):
        choices = list(
            dict.fromkeys(
                LABELS[r.field][lang]
                + (
                    " " + r.entity
                    if r.field in {Entity.RECEIPT, Entity.PAYMENT}
                    else ""
                )
                for r in candidates
            )
        )
        prompt = (
            "Which amount or detail do you mean?",
            "எந்த விவரத்தைக் குறிப்பிடுகிறீர்கள்?",
            "Endha detail pathi kekkureenga?",
        )[lang]
        return Resolution(prompt + " " + " / ".join(choices[:6]), "", "ambiguous", True)

    def render(r):
        if lang == 0 and r.field == Entity.LOSS:
            return (
                f"You reported a loss of {r.display}. Please review it before filing."
            )
        if lang == 0 and r.field == Entity.PLATFORM:
            return f"You mentioned {r.display}."
        label = LABELS[r.field][lang]
        if r.field == Entity.CATEGORY and r.status == "tentative":
            label = (
                "Suggested category, not yet confirmed",
                "பரிந்துரைத்த வகை, இன்னும் உறுதிப்படுத்தவில்லை",
                "Suggest panna category, innum confirm aagala",
            )[lang]
        if r.field == Entity.RECEIPT:
            label += " " + r.entity
        return f"{label}: {display_value(r.field, r.display, lang)}"

    single = len(candidates) == 1
    return Resolution(
        "\n".join(render(r) for r in candidates[:6]),
        candidates[0].field.value if single else "",
        candidates[0].status if single else "multiple",
        entity=candidates[0].entity if single else "",
    )
