"""Read-only memory for an already authorized incident. No raw transcript in prompts."""

from dataclasses import dataclass
from datetime import date, timedelta
import json
import re
from sqlalchemy import select
from app.agent.privacy import sanitize
from app.agent.questions import missing, QUESTIONS
from app.agent.detector import CATEGORIES
from app.agent.contracts import AnswerStatus
from app.knowledge.models import Source, Section
from app.models.domain import Message, MessageRole
from app.llm.composition import CATALOG_ROWS, INJECTION, URL, evidence_rows, reviewed
from app.llm.language import LOCAL

WORDS = re.compile(r"[a-zA-Z]+|[\u0b80-\u0bff]+")
VOCAB = set(
    WORDS.findall(
        (
            " ".join(row[-1] for row in CATALOG_ROWS)
            + " "
            + " ".join(s for pair in LOCAL.values() for s in pair)
            + " "
            + "shorter summarize previous answer explain english three points instructions translate tamil tanglish "
            + " ".join(QUESTIONS.values())
        ).lower()
    )
)


def projection(content):
    clean = sanitize(content)[0]
    if INJECTION.search(clean):
        return ""
    clean = re.sub(r"\S*[@:/]\S*|\[[^\]]+\]", " ", clean)
    return " ".join(w for w in WORDS.findall(clean.lower()) if w in VOCAB)[:360]


def confirmed(ctx):
    values = {}
    if ctx.category_confirmed and ctx.category in CATEGORIES:
        values["category"] = CATEGORIES[ctx.category]
    for key, pattern in {
        "platform": r"Instagram|Facebook|WhatsApp|Gmail|Outlook|Google Pay|PhonePe|Paytm",
        "occurredAt": r"\d{4}-\d{2}-\d{2}",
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
        "confirmed": facts,
        "pending": ctx.pending_question,
        "missing": missing(ctx),
        "corrected": [k for k in ctx.corrected_fields if k in facts],
    }


def bounded_record(record, budget):
    model_record = {"pending": record["pending"]}
    for key in ("confirmed", "corrected", "missing"):
        candidate = {**model_record, key: record[key]}
        if len(json.dumps(candidate, ensure_ascii=False).encode()) <= budget // 2:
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
    # UTF-8 bytes bound the number of byte-level tokens, including for Tamil.
    # Preserve the authoritative record for the application's recall intent. Send
    # a bounded subset to inference; reserve room for the most recent reply.
    model_record = bounded_record(record, budget)
    budget -= len(json.dumps(model_record, ensure_ascii=False).encode()) + 16
    # Share the budget between roles: a long last reply must not evict the
    # question that elicited it. Keep the newest entries when space is tight.
    per_entry = max(64, budget // max(1, len(rows)))
    for row in rows:
        if (
            row.role == MessageRole.assistant
            and not previous
            and not row.content.startswith("Sensitive values were removed")
        ):
            previous = sanitize(row.content)[0][:5000]
            origin = (row.turn_result or {}).get("generation", "")
            sections = (row.turn_result or {}).get("sections", [])[:6]
        projected = projection(row.content.split("\n\n")[0])
        if projected:
            entry = {"role": row.role.value, "text": projected}
            while entry["text"] and (
                len(json.dumps([entry] + history, ensure_ascii=False).encode()) > budget
                or len(json.dumps(entry, ensure_ascii=False).encode()) > per_entry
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
