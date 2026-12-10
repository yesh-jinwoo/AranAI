"""Read a single owner-locked incident without replaying its transcript."""
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from sqlalchemy import select

from app.agent.contracts import AnswerStatus, Fact
from app.agent.detector import CATEGORIES
from app.agent.engine import restore
from app.agent.questions import QUESTIONS, required
from app.documents.fields import PATTERNS, normalized
from app.knowledge.models import Section, Source
from app.llm.composition import reviewed
from app.ml.classifier import FAMILY
from app.models.domain import Message, MessageRole
from app.schemas.consolidated import (
    Assessment, AttachmentFacts, Completeness, ConsolidatedIncident, Discrepancy,
    IncidentFact, Money, ReviewedValue,
)
from app.services.reports import filing_value

FACT_KEYS = (set(QUESTIONS) - {"category", "suspects"}) | {"timeApprox", "timeline", "complaintSubmitted"}
OPTIONAL = {"suspects", "actionsTaken", "evidenceReferences"}
METHODS = {"prototype_ml", "ml_family_rule_subtype", "deterministic_rules"}
RELATIVE = re.compile(r"\b(?:yesterday|today|last (?:week|month|night)|(?:a|\d{1,2}) days? ago)\b", re.I)
PRIVATE = re.compile(r"\b(?:[A-Z]{5}\d{4}[A-Z]|\d{4}[ -]?\d{4}[ -]?\d{4}|[a-f\d]{32,}|\d{8,})\b|(?<![A-Za-z0-9])(?:session(?: secret| token)?|secret|token|recovery code)\s*[:=]\s*\S+", re.I)


def safe_text(value):
    if not isinstance(value, str):
        return None
    return PRIVATE.sub("[identifier removed]", filing_value("text", value)) or None


def money(value):
    if not isinstance(value, dict) or value.get("currency", "INR") != "INR":
        return None
    try:
        amount = Decimal(str(value["amount"]))
        if not amount.is_finite() or not 0 <= amount <= 100_000_000 or amount != amount.quantize(Decimal(".01")):
            return None
        return Money(amount=format(abs(amount), ".2f"), currency="INR")
    except (KeyError, InvalidOperation, ValueError):
        return None


def fact_value(key, raw):
    if key == "financialLoss":
        return money(raw)
    if key in {"transactionAuthorized", "accountAccessible", "complaintSubmitted"}:
        return raw if isinstance(raw, bool) else None
    if key == "actionsTaken" and isinstance(raw, list):
        return [text for v in raw[:12] if (text := safe_text(v))] or None
    return safe_text(raw)


def date_value(db, incident, fact, value):
    # Earlier intake derived dates for 'yesterday' in server time. Recover the
    # expression from its single source turn without assuming a reporter timezone.
    if fact.source_message_id != "user-edit":
        original = db.scalar(select(Message.content).where(
            Message.incident_id == incident.id, Message.role == MessageRole.user,
            Message.client_message_id == fact.source_message_id))
        match = RELATIVE.search(original or "")
        if match and (not value or value not in (original or "")):
            return match[0].lower(), "approximate"
    try:
        return date.fromisoformat(value).isoformat(), "date"
    except (ValueError, TypeError):
        return value, "approximate"


def read_facts(db, incident, ctx):
    collected = dict(ctx.facts)
    if not incident.conversation_context:
        for row in incident.fields:
            if row.provenance.value in {"user", "ai_confirmed"}:
                if row.field_key == "category" and isinstance(row.value, dict):
                    ctx.category = row.value.get("code")
                    ctx.category_confirmed = ctx.category in CATEGORIES
                    ctx.category_method = "user"
                else:
                    collected[row.field_key] = Fact(row.value, AnswerStatus.PROVIDED, "user-edit")
    origins = dict(db.execute(select(Message.client_message_id, Message.id).where(
        Message.incident_id == incident.id, Message.role == MessageRole.user,
        Message.client_message_id.in_([f.source_message_id for k,f in collected.items() if k in FACT_KEYS])
    )).all()) if collected else {}
    facts = {}
    for key in sorted(FACT_KEYS & collected.keys()):
        fact = collected[key]
        status = fact.status
        value, precision = None, None
        origin = "unknown"
        if status in {AnswerStatus.PROVIDED, AnswerStatus.INFERRED}:
            value = fact_value(key, fact.value)
            if value is None:
                status = AnswerStatus.UNKNOWN
            else:
                if key == "occurredAt":
                    value, precision = date_value(db, incident, fact, value)
                origin = ("inference" if status == AnswerStatus.INFERRED else
                          "user_corrected" if key in ctx.corrected_fields else
                          "user_confirmed" if fact.source_message_id == "user-edit" else "user")
        facts[key] = IncidentFact(value=value, origin=origin, status=status.value, sourceMessageId=origins.get(fact.source_message_id), precision=precision)
    return facts


def attachments(rows):
    result = []
    seen_digests = {}
    for row in sorted(rows, key=lambda r: str(r.id)):
        info = row.analysis or {}
        reviewed = []
        pending = 0
        for field in info.get("fields", []):
            if not isinstance(field, dict) or field.get("confirmed") is not True:
                pending += 1
                continue
            key, raw = field.get("key"), field.get("value")
            if key not in PATTERNS or not isinstance(raw, str):
                continue
            try:
                value = normalized(key, raw)
            except ValueError:
                continue
            if key == "amount":
                value = money(dict(amount=value, currency="INR"))
            method, page = field.get("method"), field.get("page")
            reviewed.append(ReviewedValue(key=key, value=value,
                page=page if type(page) is int and page > 0 else None,
                method=method if method in {"text", "pdf-text", "ocr"} else None))
        digest = info.get("sha256")
        valid_digest = digest if isinstance(digest, str) and re.fullmatch("[a-f0-9]{64}", digest) else None
        duplicate_of = None
        if valid_digest:
            if valid_digest in seen_digests:
                duplicate_of = seen_digests[valid_digest]
            else:
                seen_digests[valid_digest] = row.id
        conf_status = (
            "confirmed" if reviewed and pending == 0 else
            "partial" if reviewed and pending > 0 else
            "unconfirmed" if pending > 0 else "none"
        )
        result.append(AttachmentFacts(id=row.id, mimeType=row.mime_type if row.mime_type in
            {"image/png","image/jpeg","application/pdf","text/plain"} else "application/octet-stream",
            sha256=valid_digest,
            confirmed=reviewed, pendingCount=pending,
            confirmationStatus=conf_status, duplicateOf=duplicate_of))
    return result


def classify(ctx):
    source = ctx.last_suggestion or {}
    code = source.get("code", ctx.category)
    method = source.get("method", ctx.category_method)
    valid = code in CATEGORIES and method in METHODS
    version = source.get("version")
    confirmed = ctx.category if ctx.category_confirmed and ctx.category in CATEGORIES else None
    suggested = code if valid else None
    conf_status = "confirmed" if confirmed else "suggested" if suggested else "unclassified"
    effective_method = method if valid else ("user" if confirmed and ctx.category_method == "user" else None)
    return Assessment(suggestedFamily=FAMILY.get(code, code) if valid else None, suggested=suggested,
        confirmed=confirmed, confirmationStatus=conf_status,
        method=effective_method, modelVersion=version if valid and version in {"prototype-1","prototype-2"} else None,
        confidence=source.get("confidence", ctx.category_confidence) if valid else None)


def compare(facts, evidence):
    conflicts = []
    for item in evidence:
        if item.duplicateOf is not None:
            continue
        for field in item.confirmed:
            key = {"amount":"financialLoss", "platform":"platform", "date":"occurredAt"}.get(field.key)
            fact = facts.get(key)
            if not fact or fact.status != "provided" or fact.precision == "approximate":
                continue
            if key == "platform" and isinstance(fact.value, str) and isinstance(field.value, str):
                if fact.value.strip().casefold() == field.value.strip().casefold():
                    continue
            elif fact.value == field.value:
                continue
            conflicts.append(Discrepancy(field=key, evidenceId=item.id, evidenceField=field.key,
                reason="Reported loss differs from this transaction. Clarify their relationship." if key == "financialLoss"
                else "The evidence and incident describe different values. Check whether they refer to the same event."))
    return conflicts


def assess(ctx, facts, category, evidence, conflicts):
    keys = required(category.confirmed or category.suggested)
    # Suspect identifiers are optional and intentionally omitted from the read model.
    available = {key for key,f in facts.items() if f.status == "provided"}
    if category.confirmed:
        available.add("category")
    if any(item.confirmed for item in evidence):
        available.add("evidenceReferences")
    if ctx.answered("suspects") and ctx.facts["suspects"].value:
        available.add("suspects")
    unknown = sorted(k for k,f in ctx.facts.items() if k in keys and f.status == AnswerStatus.UNKNOWN)
    skipped = sorted(k for k,f in ctx.facts.items() if k in keys and f.status == AnswerStatus.SKIPPED)
    unconfirmed = sorted(k for k,f in facts.items() if f.status == "inferred")
    if category.suggested and not category.confirmed:
        unconfirmed.append("category")
    if any(item.pendingCount > 0 and item.duplicateOf is None for item in evidence):
        unconfirmed.append("evidence")
    missing = [key for key in keys if key not in available]
    essential = [key for key in missing if key not in OPTIONAL]
    follow = [QUESTIONS[k] for k in missing if k not in unknown + skipped]
    ready = "description" in available
    reasons = [] if ready else ["An incident description is needed to start a draft."]
    if essential:
        reasons.append("Some essential details remain open.")
    if any(item.pendingCount > 0 and item.duplicateOf is None for item in evidence):
        reasons.append("Some extracted evidence fields have not been confirmed yet.")
    if conflicts:
        reasons.append("Review differences between the incident and attached evidence.")
    return Completeness(available=sorted(available), essentialMissing=essential,
        optionalMissing=[k for k in missing if k in OPTIONAL], unknown=unknown, skipped=skipped,
        unconfirmed=unconfirmed, notApplicable=sorted({"accountAccessible","transactionAuthorized","financialLoss"}-set(keys)-available) if category.confirmed else [],
        followUpQuestions=list(dict.fromkeys(c.reason for c in conflicts))+follow, draftReady=ready, reasons=reasons)


def guidance_references(db, incident):
    # Read only section IDs from the most recent assistant turns, never message bodies.
    rows = db.scalars(select(Message.turn_result["sections"]).where(
        Message.incident_id == incident.id, Message.role == MessageRole.assistant
    ).order_by(Message.created_at.desc(), Message.id.desc()).limit(12))
    ids = {k for values in rows if isinstance(values,list) for k in values[:6] if isinstance(k,str)}
    if not ids:
        return []
    pairs = db.execute(select(Section, Source).join(Source).where(
        Section.id.in_(ids), Source.active.is_(True),
        Source.verified.between(date.today()-timedelta(days=180),date.today())))
    return sorted(section.id for section,_ in reviewed(pairs))


def consolidate(db, incident, *, at=None):
    ctx = restore(incident.conversation_context or {})
    facts = read_facts(db, incident, ctx)
    category = classify(ctx)
    evidence = attachments(incident.evidence)
    conflicts = compare(facts, evidence)
    return ConsolidatedIncident(incidentId=incident.id, revision=incident.version,
        createdAt=incident.created_at, updatedAt=incident.updated_at, status=incident.status.value, consolidatedAt=at or datetime.now(UTC), state=ctx.state,
        preferredLanguage=ctx.preferred_language if ctx.preferred_language in {"en", "ta", "ta-Latn"} else None,
        classification=category,
        facts=facts, evidence=evidence, conflicts=conflicts,
        verifiedGuidanceSections=guidance_references(db,incident),
        guidanceGiven=sorted(ctx.guidance_given & {"financial", "account", "danger"}),
        completeness=assess(ctx, facts, category, evidence, conflicts))
