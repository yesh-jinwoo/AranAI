"""Read-only memory for an already authorized incident. No raw transcript in prompts."""

import json
import re
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select

from app.agent.contracts import AnswerStatus
from app.agent.detector import CATEGORIES
from app.agent.privacy import sanitize
from app.agent.questions import QUESTIONS, missing
from app.knowledge.models import Section, Source
from app.llm.composition import contains_directive, evidence_rows, reviewed
from app.models.domain import Message, MessageRole


def estimate(value):
    """Heuristic for JSON context, not a tokenizer. Reserve more for non-ASCII."""
    encoded = json.dumps(value, ensure_ascii=False)
    ascii_count = sum(c.isascii() for c in encoded)
    return (ascii_count + 2) // 3 + 2 * (len(encoded) - ascii_count)


def projection(content):
    """Untrusted text only. Drop contact details, payment identifiers and links."""
    from app.core.privacy import strip_zero_width
    clean = sanitize(strip_zero_width(content))[0]
    if contains_directive(clean):
        return ""
    clean = re.sub(r"(?i)(?:my name is|i am called|என் பெயர்|en peru|my address is)\s+[^.,!?\n]+", "[private]", clean)
    clean = re.sub(r"\S*(?:@|://|www\.)\S*|\[[^\]]*\]|\b[A-Za-z]{5}\d{4}[A-Za-z]\b", " ", clean)
    clean = re.sub(r"(?i)\b(?:otp|pin|password|cvv|token|passcode)\s*[:=]?\s*\S+|\b[\w-]{24,}\b", "[private]", clean)
    clean = re.sub(r"\d(?:[ .-]?\d){5,}", "[number]", clean)
    clean = re.sub(r"(?i)\b(?:account|card|reference|ref|txn|transaction|upi)\s*(?:no\.?|number|id|#)\s*[:=]?\s*\S+", "[identifier]", clean)
    return " ".join(clean.split())[:400]


def confirmed(ctx):
    values = {}
    if ctx.category_confirmed and ctx.category in CATEGORIES:
        values["category"] = CATEGORIES[ctx.category]
    for key, pattern in {
        "platform": r"Instagram|Facebook|WhatsApp|Gmail|Outlook|Google Pay|PhonePe|Paytm",
        "occurredAt": r"\d{4}-\d{2}-\d{2}|today|yesterday",
        "timeApprox": r"morning|afternoon|evening|night|\d{1,2}(:\d{2})?\s*(am|pm)",
    }.items():
        fact = ctx.facts.get(key)
        if (
            fact
            and fact.status == AnswerStatus.PROVIDED
            and isinstance(fact.value, str)
            and re.fullmatch(pattern, fact.value, re.I)
        ):
            values[key] = fact.value
    fact = ctx.facts.get("financialLoss")
    if fact and fact.status == AnswerStatus.PROVIDED and isinstance(fact.value, dict):
        amount = fact.value.get("amount")
        if (
            type(amount) in (int, float)
            and 0 <= amount <= 100_000_000
            and fact.value.get("currency") == "INR"
        ):
            values["financialLoss"] = f"INR {amount:g}"
    rows = evidence_rows(ctx)
    if rows:
        values["confirmedDocuments"] = rows
    return values


@dataclass
class Memory:
    history: list
    previous: str
    cited_sections: list
    origin: str
    sections: list
    incident: dict
    model_record: dict


def incident_record(ctx):
    facts = confirmed(ctx)
    return {
        "unresolved": [key for key, fact in ctx.facts.items()
                       if key in QUESTIONS and fact.status in (AnswerStatus.UNKNOWN, AnswerStatus.INFERRED)],
        "tentative_category": ctx.category if not ctx.category_confirmed else None,
        "confirmed": facts,
        "pending": ctx.pending_question,
        "missing": missing(ctx),
        "corrected": [k for k in ctx.corrected_fields if k in facts],
    }


def bounded_record(record, budget):
    model_record = {"pending": record["pending"]}
    for key in ("confirmed", "tentative_category", "corrected", "unresolved", "missing"):
        candidate = {**model_record, key: record[key]}
        if estimate(candidate) <= budget // 2:
            model_record = candidate
    return model_record


def load(db, item, ctx, settings):
    rows = db.scalars(
        select(Message)
        .where(Message.incident_id == item.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(2 * getattr(settings, "llm_memory_turns", 4))
    ).all()
    record = incident_record(ctx)
    history = []
    previous = ""
    origin = ""
    sections = []
    budget = getattr(settings, "llm_memory_tokens", 512)
    model_record = bounded_record(record, budget)
    budget -= estimate(model_record) + 8
    per_entry = min(110, max(48, budget // min(4, max(1, len(rows)))))
    for row in rows:
        version = (row.turn_result or {}).get("incident_revision")
        if version is not None and version != item.version:
            continue
        # Legacy rows lack a revision. Exclude them after corrections and
        # never replay unverifiable record replies as a previous answer.
        if version is None and (
            ctx.corrected_fields
            or (row.turn_result or {}).get("generation") == "incident_record"
        ):
            continue
        if (
            row.role == MessageRole.assistant
            and not previous
            and not row.content.startswith("Sensitive values were removed")
        ):
            previous = sanitize(row.content)[0][:5000]
            origin = (row.turn_result or {}).get("generation", "")
            sections = (row.turn_result or {}).get("sections", [])[:6]
        if (row.turn_result or {}).get("artifact"):
            continue
        if row.role == MessageRole.assistant and row.content.startswith(("**Incident Timeline", "**Incident Report", "**Evidence Summary")):
            continue
        projected = projection(row.content.split("\n\n")[0])[:160]
        # Keep room for the actual question and pending field when the
        # assistant just emitted the fixed account-safety preamble.
        if (row.role == MessageRole.assistant
                and (row.turn_result or {}).get("generation") == "urgent_guidance"
                and row.content.startswith("Use the provider’s official recovery")):
            projected = "Account recovery safety guidance."
        if projected:
            entry = {"role": row.role.value, "text": projected}
            while entry["text"] and (
                estimate([entry] + history) > budget
                or estimate(entry) > per_entry
            ):
                entry["text"] = (
                    entry["text"].rsplit(" ", 1)[0] if " " in entry["text"] else ""
                )
            if not entry["text"]:
                break
            history.insert(0, entry)
    cited = next(
        (
            (m.turn_result or {}).get("sections", [])
            for m in rows
            if m.role == MessageRole.assistant and (m.turn_result or {}).get("sections")
        ),
        [],
    )
    return Memory(history, previous, cited[:6], origin, sections, record, model_record)


def prior_citations(db, item):
    """Retrieve only the latest server citation identifiers, never prior prose."""
    sections = Message.turn_result["sections"]
    return (
        db.scalar(
            select(sections)
            .where(
                Message.incident_id == item.id,
                Message.role == MessageRole.assistant,
                sections.as_string().is_not(None),
            )
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        or []
    )


def current_sections(db, memory, ctx, earlier_link=False):
    keys = memory.cited_sections if earlier_link else memory.sections
    stmt = (
        select(Section, Source)
        .join(Source)
        .where(
            Source.active.is_(True),
            Source.verified.between(date.today() - timedelta(days=180), date.today()),
        )
    )
    if keys:
        pairs = {c.id: (c, s) for c, s in db.execute(stmt.where(Section.id.in_(keys)))}
        ordered = [pairs[k] for k in keys if k in pairs]
        return ordered if len(reviewed(ordered)) == len(keys) else []
    # Older replies have server-attached source references but no section metadata.
    ids = re.findall(r"\[([a-z0-9_-]+)\] [^\n]* · https://", memory.previous)
    if not ids or not ctx.last_topics:
        return []
    pairs = list(
        db.execute(stmt.where(Source.id.in_(ids), Section.topic.in_(ctx.last_topics)))
    )
    return reviewed(sorted(pairs, key=lambda p: ctx.last_topics.index(p[0].topic)))


def prior_focus(db, item, previous, text):
    """Only explicit callbacks may look past the last answer.

    Find a single most recent focused monetary reply at the current revision.
    Ambiguous and deleted referents must not fall back to older revisions.
    """
    if not re.search(
        r"\b(?:last|previous|earlier) (?:sum|amount|figure|number)\b", text, re.I
    ):
        return previous
    result = Message.turn_result
    stmt = (
        select(result)
        .where(
            Message.incident_id == item.id,
            Message.role == MessageRole.assistant,
            result["incident_revision"].as_integer() == item.version,
            result["focus"]
            .as_string()
            .in_(("financialLoss", "transaction", "receipt", "")),
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(1)
    )
    return db.scalar(stmt) or previous


def mentioned_provider(db, item, *, bank=False):
    """Recall a single named service from a recent question without creating a fact."""
    from app.knowledge.retrieval import DENIED_PROVIDER, PROVIDER_NAMES, provider_text

    names = {"instagram": "Instagram", "facebook": "Facebook", "whatsapp": "WhatsApp",
             "gmail": "Gmail", "outlook": "Outlook", "hotmail": "Hotmail",
             "google": "Google", "microsoft": "Microsoft"}
    banks = {
        "sbi": "SBI", "state bank of india": "SBI", "hdfc": "HDFC Bank",
        "icici": "ICICI Bank", "axis bank": "Axis Bank", "indian bank": "Indian Bank",
        "canara bank": "Canara Bank", "bank of baroda": "Bank of Baroda",
        "indian overseas bank": "Indian Overseas Bank", "kotak": "Kotak",
    }
    turns = db.scalars(
        select(Message).where(Message.incident_id == item.id, Message.role == MessageRole.user)
        .order_by(Message.created_at.desc(), Message.id.desc()).limit(6)
    )
    for row in turns:
        if (row.turn_result or {}).get("incident_revision") != item.version:
            break
        if contains_directive(row.content):
            continue
        if bank:
            matches = {label for name, label in banks.items()
                       if re.search(rf"\b{name}\b", row.content, re.IGNORECASE)}
            if matches:
                return matches.pop() if len(matches) == 1 else None
            continue
        text = DENIED_PROVIDER.sub(" ", provider_text(row.content))
        found = set(re.findall(rf"\b(?:{PROVIDER_NAMES})\b", text))
        if found:
            return names.get(found.pop()) if len(found) == 1 else None
    return None


def recent_loss_review(db, item, ctx):
    """Recompute from this revision only, never from generated text or an old total."""
    from app.agent.loss_review import CALLBACK, Review, calculate

    rows = db.execute(
        select(Message.content, Message.turn_result["incident_revision"].as_integer())
        .where(Message.incident_id == item.id, Message.role == MessageRole.user)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(4)
    )
    for text, revision in rows:
        if revision != item.version:
            break
        clean, filtered = sanitize(text)
        if filtered:
            break
        if not CALLBACK.fullmatch(clean.strip()):
            return calculate(clean.strip().casefold(), ctx) or Review((), False)
    return Review((), False)
