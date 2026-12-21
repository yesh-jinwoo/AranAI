from datetime import UTC, datetime, timedelta
import re
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import Field
from sqlalchemy import select, func, delete
from sqlalchemy.orm import Session
from app.schemas.consolidated import ConsolidatedIncident
from app.services.consolidation import consolidate
from app.llm.turn import orchestrate
from app.llm.references import resolve
from app.llm.memory import prior_focus, recent_loss_review
from app.agent.loss_review import CALLBACK
from time import monotonic
from app.agent.diagnostics import measure_turn
from app.agent.objective import recognize, G, Objective
from app.db.session import get_session
from app.models.domain import AnonymousSession, Incident, Message, MessageRole, MessageKind
from app.schemas.common import APIModel
from app.schemas.incidents import CreateIncidentRequest, CategoryCode
from app.services.ownership import owner
from app.services.conversations import represent, persist_context, response, message_json
from app.agent.engine import restore, snapshot
from app.agent.intent import (
    EvidenceRequest,
    ReportReviewRequest,
    TimelineRequest,
    parse_evidence_request,
    parse_pdf_download_request,
    parse_report_request,
    parse_report_review_request,
    parse_timeline_request,
)
from app.agent.privacy import sanitize, sanitize_tree
from app.agent.contracts import Fact, AnswerStatus
from app.llm.composition import INJECTION
from app.llm.followup import output_language
from app.llm.language import language, LANGUAGE_ACK, local_notice
from app.models.domain import AnonymousSession, Incident, Message, MessageRole, MessageKind, ReportGeneration
from app.schemas.evidence_summary import EvidenceSummaryResponse
from app.schemas.incidents import CreateIncidentRequest, CategoryCode, FinancialLoss
from app.schemas.report_review import ReportRegenerateRequest, ReportReviewResponse
from app.schemas.timeline import IncidentTimeline
from app.services.evidence_summary import build_evidence_summary
from app.services.report_composition import compose_report_draft, mark_stale_if_needed
from app.services.report_review import (
    REVIEW_GENERATOR_VERSION,
    ReviewConflictError,
    create_or_get_review,
    get_review,
    regenerate_review,
)
from app.services.timeline import build_timeline

router = APIRouter(prefix='/incidents', tags=['conversations'])

class Turn(APIModel):
    clientMessageId: str = Field(min_length=1, max_length=128, pattern=r'^[A-Za-z0-9_-]+$')
    content: str = Field(min_length=1, max_length=4000)
    pendingField: str | None = Field(default=None, max_length=64)

class Confirmation(APIModel):
    category: CategoryCode
    confirmedByUser: bool

def access(db, request, res, incident_id=None, create_session=False):
    session = owner(db, request, res, create=create_session)
    if incident_id is None: return session
    if session is None: raise HTTPException(404)
    item = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.owner_session_id == session.id).with_for_update())
    if item is None: raise HTTPException(404)
    return item

@router.post('', status_code=201)
def create(body: CreateIncidentRequest, request: Request, res: Response, db: Session = Depends(get_session)):
    session = access(db, request, res, create_session=True)
    db.execute(select(AnonymousSession.id).where(AnonymousSession.id == session.id).with_for_update())
    if db.scalar(select(func.count()).select_from(Incident).where(Incident.owner_session_id == session.id)) >= 100:
        raise HTTPException(429)
    item = Incident(owner_session_id=session.id, reference='ARAN-'+uuid4().hex[:16], conversation_context={})
    db.add(item)
    db.flush()
    result = represent(item)
    db.commit()
    return result

@router.get('')
def history(request: Request, res: Response, db: Session = Depends(get_session)):
    session = access(db, request, res)
    items = [] if session is None else db.scalars(select(Incident).where(Incident.owner_session_id == session.id).order_by(Incident.updated_at.desc())).all()
    return {'items': [represent(x) for x in items], 'page': 1, 'pageSize': 100, 'total': len(items)}

@router.get('/{incident_id}')
@router.get('/{incident_id}/progress')
def detail(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    return represent(access(db, request, res, incident_id))

@router.get('/{incident_id}/consolidated', response_model=ConsolidatedIncident)
def consolidated(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    return consolidate(db, access(db, request, res, incident_id))


@router.get('/{incident_id}/timeline', response_model=IncidentTimeline)
def timeline(incident_id: UUID, request: Request, res: Response, tz: str | None = None, db: Session = Depends(get_session)):
    if tz is not None:
        try:
            ZoneInfo(tz)
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(422, detail="Invalid timezone.")
    item = access(db, request, res, incident_id)
    result = build_timeline(db, item, timezone_name=tz)
    db.rollback()
    return result


@router.get('/{incident_id}/evidence-summary', response_model=EvidenceSummaryResponse)
def evidence_summary(
    incident_id: UUID,
    request: Request,
    res: Response,
    lang: Literal["en", "ta", "ta-Latn"] | None = None,
    db: Session = Depends(get_session),
):
    item = access(db, request, res, incident_id)
    ctx = restore(item.conversation_context or {})
    target_lang = lang or ctx.preferred_language or ctx.language or "en"
    if target_lang not in {"en", "ta", "ta-Latn"}:
        target_lang = "en"
    result = build_evidence_summary(db, item, language=target_lang)
    db.rollback()
    return result

@router.get('/{incident_id}/messages')
def messages(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    access(db, request, res, incident_id)
    items = db.scalars(select(Message).where(Message.incident_id == incident_id).order_by(Message.created_at, Message.id)).all()
    return {'items': [message_json(m) for m in items]}

def format_draft_summary(draft, *, include_missing: bool = False) -> str:
    lang = draft.metadata.language
    labels = {
        "en": ("Generation method", "Missing information", "Conflicts", "Follow-up questions", "No essential information is missing.", "Review reminder"),
        "ta": ("உருவாக்க முறை", "விடுபட்ட தகவல்கள்", "முரண்பாடுகள்", "கூடுதல் கேள்விகள்", "முக்கிய தகவல்கள் எதுவும் விடுபடவில்லை.", "சரிபார்ப்பு நினைவூட்டல்"),
        "ta-Latn": ("Uruvaakka murai", "Vidupatta thagaval", "Muranpaadugal", "Kooduthal kelvigal", "Mukkiya thagaval edhuvum vidupadavillai.", "Saripaarppu ninaivoottal"),
    }.get(lang, ("Generation method", "Missing information", "Conflicts", "Follow-up questions", "No essential information is missing.", "Review reminder"))
    method_lbl, missing_lbl, conflict_lbl, followup_lbl, none_missing_lbl, review_lbl = labels

    lines = [
        f"**{draft.title}**",
        draft.executiveSummary,
        f"{method_lbl}: {draft.metadata.generationMethod}",
    ]
    mc = draft.missingAndConflicts
    missing_items = list(dict.fromkeys([*mc.essentialMissing, *mc.optionalMissing, *mc.unconfirmed]))
    if missing_items:
        lines.append(f"{missing_lbl}: {', '.join(missing_items)}")
    elif include_missing:
        lines.append(none_missing_lbl)

    if mc.conflicts:
        conflict_text = "; ".join(getattr(c, "summary", None) or str(c) for c in mc.conflicts)
        lines.append(f"{conflict_lbl}: {conflict_text}")

    if include_missing and mc.followUpQuestions:
        lines.append(f"{followup_lbl}: " + " | ".join(mc.followUpQuestions))

    if getattr(draft, "timeline", None) is not None:
        tl = draft.timeline
        lines.append(f"Timeline: {len(tl.events)} chronological event(s), {len(tl.undatedEvents)} undated event(s).")

    lines.append(f"{review_lbl}: {draft.disclaimer}")
    return "\n\n".join(lines)


def _format_event_time(ev) -> str:
    parts = [p for p in (ev.occurredDate, ev.occurredTime) if p]
    if parts:
        return " ".join(parts)
    if ev.originalExpression:
        return ev.originalExpression
    if ev.timeDescription:
        return ev.timeDescription
    return ev.precision


def _event_matches(ev, query: str) -> bool:
    tokens = [t for t in re.findall(r"[a-z0-9\u0b80-\u0bff]+", query.lower()) if len(t) > 2]
    synonyms = {
        "payment": ("paid", "transaction", "transfer", "debited", "upi"),
        "paid": ("payment", "transaction", "transfer"),
        "transfer": ("transaction", "paid", "payment", "debited"),
        "money": ("transaction", "loss", "paid", "debited"),
        "bank": ("bank_contacted", "1930"),
        "complaint": ("complaint_submitted", "complaint_acknowledgement"),
    }
    expanded = set(tokens)
    for tok in tokens:
        expanded.update(synonyms.get(tok, ()))
    haystack = f"{ev.title} {ev.description} {ev.eventType} {ev.platform or ''}".lower()
    return any(tok in haystack for tok in expanded)


def format_timeline_summary(tl: IncidentTimeline, req: TimelineRequest, lang: str) -> str:
    def _line(idx: int, ev) -> str:
        return f"{idx}. [{_format_event_time(ev)}] {ev.title} — {ev.description}"

    if req.kind == "missing_dates":
        lines = []
        if tl.missingTemporalInfo:
            lines.append("Missing or unclear dates/times: " + "; ".join(tl.missingTemporalInfo))
        if tl.undatedEvents:
            lines.append("Undated events needing date/time confirmation:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.undatedEvents, 1)))
        if tl.uncertainOrderEvents:
            lines.append("Uncertain-order events:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.uncertainOrderEvents, 1)))
        return "\n\n".join(lines) if lines else "No missing dates or temporal gaps were detected."

    if req.kind == "first":
        if tl.events:
            return "First recorded chronological event:\n" + _line(1, tl.events[0])
        if tl.uncertainOrderEvents:
            return "No confirmed chronological order yet. Earliest uncertain event:\n" + _line(1, tl.uncertainOrderEvents[0])
        if tl.undatedEvents:
            # Report relative order only. Weekdays do not establish calendar dates.
            narrative = " ".join(event.description for event in tl.undatedEvents)
            mentions = re.findall(
                r"\b(Gmail|Instagram|Facebook|Outlook|WhatsApp|PhonePe|Paytm|GPay)(?:\s+(?:account|mailbox|profile|inbox|wallet))?(?:\s+(?:was |got )?(?:accessed|opened|hacked|compromised|locked))?\s+on\s+"
                r"(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
                narrative, re.I,
            )
            if len(mentions) == 2 and mentions[0][1].lower() != mentions[1][1].lower():
                weekdays = "monday tuesday wednesday thursday friday saturday sunday".split()
                (first, day), (second, later) = sorted(
                    mentions, key=lambda pair: weekdays.index(pair[1].lower())
                )
                return (f"If both events happened in the same week, {first} on {day} came first, "
                        f"before {second} on {later}. Exact dates are unconfirmed.")
            return "No dated events are available yet. Undated events:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.undatedEvents, 1))
        return "No timeline events have been recorded yet."

    if req.kind == "after" and req.query:
        for idx, ev in enumerate(tl.events):
            if _event_matches(ev, req.query):
                later = tl.events[idx + 1 :]
                if later:
                    return f"Events after {ev.title}:\n" + "\n".join(_line(i, e) for i, e in enumerate(later, 1))
                return f"No later dated events were recorded after {ev.title}."
        return f"No recorded event matched '{req.query}'."

    if req.kind == "when_event" and req.query:
        all_evs = [*tl.events, *tl.uncertainOrderEvents, *tl.undatedEvents]
        matches = [ev for ev in all_evs if _event_matches(ev, req.query)]
        if matches:
            return "\n".join(_line(i, ev) for i, ev in enumerate(matches, 1))
        return f"No recorded event matched '{req.query}'."

    header = {
        "ta": "**சம்பவ காலவரிசை**",
        "ta-Latn": "**Incident Timeline**",
    }.get(lang, "**Incident Timeline**")
    lines = [header]
    if tl.events:
        lines.append("Chronological events:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.events, 1)))
    else:
        lines.append("No dated chronological events recorded yet.")
    if tl.undatedEvents:
        lines.append("Undated events:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.undatedEvents, 1)))
    if tl.uncertainOrderEvents:
        lines.append("Uncertain-order events:\n" + "\n".join(_line(i, ev) for i, ev in enumerate(tl.uncertainOrderEvents, 1)))
    if tl.conflicts:
        lines.append("Temporal conflicts: " + "; ".join(f"{c.reason} ({', '.join(c.values)})" for c in tl.conflicts))
    if tl.missingTemporalInfo:
        lines.append("Missing temporal details: " + "; ".join(tl.missingTemporalInfo))
    return "\n\n".join(lines)


def format_evidence_summary(es: EvidenceSummaryResponse, req: EvidenceRequest, lang: str) -> str:
    if req.kind == "conflicts":
        if not es.conflicts:
            return "No evidence conflicts were detected between your attachments and reported incident details.\n\n" + es.limitationsStatement
        lines = ["Evidence conflicts detected:"]
        for c in es.conflicts:
            lines.append(f"- [{c.referenceCode}] ({c.field}): {c.reason}")
        lines.append(es.limitationsStatement)
        return "\n\n".join(lines)

    if req.kind == "missing":
        lines = [es.completeness.missingNote]
        if es.completeness.potentiallyUseful:
            lines.append("Potentially useful evidence for this category: " + ", ".join(es.completeness.potentiallyUseful))
        return "\n\n".join(lines)

    if req.kind == "confirm_status":
        if not es.inventory:
            return "No evidence attachments have been uploaded yet."
        lines = ["Evidence confirmation status:"]
        for item in es.inventory:
            lines.append(
                f"- [{item.referenceCode}] {item.displayName}: {item.confirmationStatus} "
                f"({len(item.confirmedFields)} confirmed field(s), {item.pendingCount} pending)"
            )
        return "\n\n".join(lines)

    if req.kind == "references":
        if not es.inventory:
            return "No evidence references are attached to this incident yet."
        lines = ["Evidence references:"]
        for item in es.inventory:
            lines.append(f"- [{item.referenceCode}] {item.displayName} ({item.category}, {item.confirmationStatus})")
        return "\n\n".join(lines)

    if req.kind == "support":
        if not es.inventory:
            return "No evidence attachments have been uploaded yet."
        lines = ["Evidence support links:"]
        for item in es.inventory:
            links = ", ".join(f"{fl.factKey} ({fl.relationship})" for fl in item.factLinks) or "no confirmed fact links yet"
            lines.append(f"- [{item.referenceCode}] {item.displayName}: {links}")
        return "\n\n".join(lines)

    header = {
        "ta": "**ஆதார சுருக்கம்**",
        "ta-Latn": "**Evidence Summary**",
    }.get(lang, "**Evidence Summary**")
    lines = [header]
    if not es.inventory:
        lines.append(es.completeness.missingNote)
    else:
        for item in es.inventory:
            lines.append(f"- [{item.referenceCode}] {item.displayName} ({item.lifecycleState}): {item.description}")
        lines.append(es.completeness.missingNote)
    if es.conflicts:
        lines.append("Conflicts: " + "; ".join(f"[{c.referenceCode}] {c.reason}" for c in es.conflicts))
    lines.append(es.limitationsStatement)
    return "\n\n".join(lines)


def format_review_summary(review: ReportReviewResponse, req: ReportReviewRequest, *, regenerate_conflict: str | None = None) -> str:
    if regenerate_conflict:
        return (
            f"Report review #{review.reportRevision} has manual edits ({', '.join(review.manualEdits)}). "
            f"{regenerate_conflict} Open the Report Review panel to choose selective regeneration or overwrite."
        )
    if req.kind == "edit":
        editable = ", ".join(review.editableFields)
        return (
            f"**Report Review (v{review.reportRevision}, state: {review.lifecycleState})**\n\n"
            f"You can edit the report in the Report Review panel or share factual corrections here in chat "
            f"(for example, updating the financial loss amount). Editable fields: {editable}."
        )
    if req.kind == "approval_readiness":
        v = review.validation
        lines = [
            f"**Approval Readiness (v{review.reportRevision}, state: {review.lifecycleState})**",
            f"Approval eligible: {'Yes' if v.approvalEligible else 'No'} | Stale: {'Yes' if review.stale else 'No'}",
        ]
        if v.errors:
            lines.append("Validation errors: " + "; ".join(v.errors))
        if v.inconsistencies:
            lines.append("Inconsistencies: " + "; ".join(v.inconsistencies))
        if v.warnings:
            lines.append("Warnings: " + "; ".join(v.warnings))
        lines.append("Final report approval cannot be completed from chat; please confirm explicitly in the Report Review panel.")
        return "\n\n".join(lines)

    lines = [
        f"**{review.content.title}** (Report v{review.reportRevision}, state: {review.lifecycleState})",
        review.content.executiveSummary,
        f"Stale: {'Yes' if review.stale else 'No'} | Approval eligible: {'Yes' if review.validation.approvalEligible else 'No'}",
        review.content.disclaimer,
    ]
    return "\n\n".join(lines)


def process(agent, db, item, text, key=None, confirm=None, provider=None):
    with measure_turn() as timings:
        return _process(agent, db, item, text, key, confirm, provider, timings)


def _process(agent, db, item, text, key, confirm, provider, timings):
    started = monotonic()
    received_at = datetime.now(UTC)
    clean, redacted = sanitize(text)
    # Normalize only a closed set of benign action pairs after filtering.
    # Preserve no raw substrings and do not relax secret detection.
    if redacted and re.fullmatch(r"i (?:changed|reset) my password and (?:signed|logged) out (?:all |other )?devices[.! ]*",text,re.I):
        clean = "I changed my password. I signed out devices."
    if key:
        previous = db.scalar(select(Message).where(Message.incident_id == item.id, Message.client_message_id == key))
        if previous:
            if sanitize(previous.content)[0] != clean or previous.turn_result is None:
                raise HTTPException(409)
            # Return the original replies with today's incident state, not a stale snapshot.
            # UUIDs and timestamps are server metadata; redact only message text.
            replies = [{**m, 'content': sanitize(m['content'])[0]} for m in previous.turn_result['messages']]
            result = response(item, replies)
            result['userMessage'] = {'id': key, 'content': clean}
            return result
    count = db.scalar(select(func.count()).select_from(Message).where(Message.incident_id == item.id, Message.created_at > datetime.now(UTC)-timedelta(minutes=1)))
    if count >= 60: raise HTTPException(429)
    ctx = restore(item.conversation_context or {})
    from app.agent.routing import route
    generation = None
    used_sections = []
    generated_draft = None
    generated_timeline = None
    generated_evidence = None
    generated_review = None
    fact_correction_applied = False
    initial_context = snapshot(ctx)
    # Only a scoped prior assistant citation may establish a link antecedent.
    prior = db.scalar(select(Message.turn_result).where(
        Message.incident_id == item.id, Message.role == MessageRole.assistant
    ).order_by(Message.created_at.desc(), Message.id.desc()).limit(1))
    tick = monotonic()
    goal = recognize(clean, ctx, previous=bool((prior or {}).get("sections")), confirm=bool(confirm))
    if (not confirm and not redacted and prior and prior.get("primary") == "loss_review"
            and CALLBACK.fullmatch(clean.strip())):
        goal = Objective(G.LOSS_REVIEW, lang=goal.lang, method="context",
                         reference="preview", loss_review=recent_loss_review(db, item, ctx))
    timings.update(primary=goal.primary.value, secondary=[x.value for x in goal.secondary],
                   certainty=goal.certainty, recognition=goal.method, ambiguity=goal.ambiguity,
                   intent_ms=round((monotonic()-tick)*1000, 3), classification=False, retrieval=False)
    reference_start = monotonic()
    memory_reply = None
    if not confirm and not redacted and not goal.protected and not goal.loss_review:
        antecedent = prior_focus(db, item, prior or {}, clean)
        memory_reply = resolve(clean, goal, ctx, item, antecedent)
    timings["reference_ms"] = round((monotonic() - reference_start) * 1000, 3)
    if memory_reply:
        timings.update(primary="ambiguous" if memory_reply.clarification else "recall",
                       recognition="context", focus=memory_reply.focus,
                       reference_status=memory_reply.status, focus_entity=memory_reply.entity,
                       ambiguity="reference" if memory_reply.clarification else None,
                       certainty="uncertain" if memory_reply.clarification else "inferred")
    kind = goal.primary
    pdf_req = parse_pdf_download_request(clean) if kind == G.DOWNLOAD else None
    report_req = parse_report_request(clean) if kind == G.DRAFT or G.DRAFT in goal.secondary else None
    timeline_req = (TimelineRequest(kind="first") if kind == G.ORDER else
                    parse_timeline_request(clean) if kind == G.TIMELINE else None)
    evidence_req = parse_evidence_request(clean) if kind == G.DOCUMENTS else None
    review_req = parse_report_review_request(clean) if kind in {G.REVIEW,G.EDIT,G.REGENERATE,G.APPROVAL,G.DELETE} else None
    # Creating a new artifact needs an unambiguous request. A draft noun
    # alone cannot authorize creation when a different operation is requested.
    conflicting_draft = (
        not confirm
        and re.search(r"\bdraft\b|அறிக்கை|வரைவு", clean, re.I)
        and re.search(r"\b(?:remove|discard|delete|erase|regenerate)\b|மீண்டும்|நீக்க|அழிக்க", clean, re.I)
        and kind not in {G.DELETE, G.REGENERATE, G.NEGATED, G.UNSAFE, G.HYPOTHETICAL}
    )
    # A broad semantic match must never fall through to intake or authorize
    # regeneration, deletion or creation without the narrow command contract.
    conflicting_draft = conflicting_draft or (
        (kind in {G.DELETE, G.REGENERATE} and not review_req)
        or (kind == G.DRAFT and not report_req)
    )
    if goal.correction is not None and not conflicting_draft:
        prior_loss = ctx.facts.get("financialLoss")
        details = prior_loss.value if prior_loss and isinstance(prior_loss.value, dict) else {}
        validated_loss = FinancialLoss.model_validate({**details, "amount": goal.correction})
        ctx.facts["financialLoss"] = Fact(validated_loss.model_dump(mode="json"), AnswerStatus.PROVIDED, key or "chat-correction")
        persist_context(db, item, ctx)
        db.flush()
        fact_correction_applied = True
    if memory_reply:
        notices = [memory_reply.text]
        interrupted, generation = True, "clarification" if memory_reply.clarification else "incident_record"
    elif conflicting_draft:
        notices = [{
            "ta": "புதிய வரைவு வேண்டுமா அல்லது பழைய அறிக்கையை மாற்ற வேண்டுமா?",
            "ta-Latn": "Pudhu draft venuma illa pazhaya report maathanuma?",
        }.get(goal.lang, "Do you want a new draft or a change to an existing report?")]
        interrupted, generation = True, "clarification"
    elif (
        goal.ambiguity and not ctx.facts and not ctx.category and not ctx.last_topics
        and not ctx.pending_question and re.search(r"\b(?:help|assist|assistance|udhavi)\b|உதவி", clean, re.I)
    ):
        # Open a category choice without saving the request for help as a
        # description or invoking the family model on an empty incident.
        notices = agent.turn(ctx, "", key or str(uuid4()))
        if goal.lang == "ta":
            notices = ["என்ன நடந்தது என்று சொல்ல முடியுமா? சம்பவத்தின் வகையையும் தேர்வு செய்யலாம்."]
        elif goal.lang == "ta-Latn":
            notices = ["Enna nadandhuchu nu solla mudiyuma? Incident type-um select pannalaam."]
        interrupted, generation = True, "clarification"
    elif goal.ambiguity:
        report_req = None
        notices = ["Which value should change — your loss or a transaction amount?" if goal.ambiguity == "money_target"
                   else "Which part do you mean — the incident details, evidence or filing a complaint?"]
        if goal.lang == "ta":
            notices = ["இழப்புத் தொகையா அல்லது பரிவர்த்தனைத் தொகையா? எதைத் திருத்த வேண்டும்?" if goal.ambiguity=="money_target" else "எதைப் பற்றிக் கேட்கிறீர்கள்? சம்பவம், ஆதாரம் அல்லது புகாரா?"]
        elif goal.lang == "ta-Latn":
            notices = ["Loss amount-aa illa transaction amount-aa? Edhai maathanum?" if goal.ambiguity=="money_target" else "Edha pathi kekkureenga — incident, proof illa complaint?"]
        interrupted, generation = True, "clarification"
    elif kind == G.LANGUAGE:
        lang = output_language(clean, ctx, "language")
        notices, interrupted, generation = [LANGUAGE_ACK[lang]], True, "language_preference"
    elif kind == G.APPROVAL and (not review_req or re.search("without|skip|bypass",clean,re.I)):
        notices = ["Review the draft in the Report Review panel. Only your explicit approval there can approve it."]
        interrupted, generation = True, "approval_required"
    elif kind in {G.REVIEW, G.EDIT, G.DOWNLOAD} and not (pdf_req or review_req):
        latest = db.scalar(
            select(ReportGeneration).where(
                ReportGeneration.incident_id == item.id,
                ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
            ).order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc()).limit(1)
        )
        if latest:
            generated_review = get_review(db, item, latest.id)
            notices = [{
                "ta": "அறிக்கையைப் பார்க்கவும் திருத்தவும் மதிப்பாய்வுப் பகுதியைப் பயன்படுத்துங்கள். ஒப்புதலுக்குப் பிறகு PDF கிடைக்கும்.",
                "ta-Latn": "Report Review panel-la paathu edit pannalaam. Approval apram PDF kidaikkum.",
            }.get(goal.lang, "Open Report Review to view or edit the saved report. PDF download requires approval of the current revision.")]
        else:
            notices = [{
                "ta": "இன்னும் அறிக்கை இல்லை. முதலில் வரைவை உருவாக்குங்கள்.",
                "ta-Latn": "Report innum illa. Mudhalil draft uruvaakkunga.",
            }.get(goal.lang, "There is no saved report for this incident yet. Ask for a draft first.")]
        interrupted, generation = True, "controlled"
    elif pdf_req is not None:
        latest_record = db.scalar(
            select(ReportGeneration)
            .where(
                ReportGeneration.incident_id == item.id,
                ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
            )
            .order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc())
        )
        if latest_record is not None:
            generated_review = get_review(db, item, latest_record.id)
            if generated_review.lifecycleState == "approved" and not generated_review.stale:
                notices = [
                    f"Your approved report (v{generated_review.reportRevision}) is ready for PDF export. "
                    "Use the Download PDF button in the Report Review panel to download it."
                ]
            elif generated_review.stale:
                notices = [
                    f"Your report (v{generated_review.reportRevision}) is stale because the incident or evidence changed. "
                    "Please regenerate, review, and re-approve it before downloading the PDF."
                ]
            else:
                notices = [
                    f"Your report (v{generated_review.reportRevision}, state: {generated_review.lifecycleState}) "
                    "must be reviewed and explicitly approved in the Report Review panel before downloading the PDF."
                ]
        else:
            notices = [
                "No approved report exists yet. Please generate, review, and approve your report first before downloading a PDF."
            ]
        interrupted, generation = True, "controlled"
    elif report_req is not None and not fact_correction_applied and re.search(r"\d", clean):
        # A draft request cannot also introduce unvalidated numeric facts.
        # Includes missed corrections in languages the extractor cannot parse.
        notices = ["Please confirm any numbers in your incident details first, then ask for the draft separately."]
        interrupted, generation = True, "clarification"
    elif report_req is not None:
        target_lang = report_req.language or ctx.preferred_language or language(clean, ctx.language) or "en"
        if target_lang not in {"en", "ta", "ta-Latn"}:
            target_lang = "en"
        consolidated_snapshot = consolidate(db, item)
        incident_id, owner_session_id = item.id, item.owner_session_id
        # Keep a correction and its draft atomic. Never release this row lock
        # or run slow generation while a corrected revision is uncommitted.
        if not fact_correction_applied:
            db.rollback()
        generated_draft = compose_report_draft(
            db,
            consolidated_snapshot,
            language=target_lang,
            provider=None if fact_correction_applied else provider,
        )
        item = db.scalar(
            select(Incident)
            .where(Incident.id == incident_id, Incident.owner_session_id == owner_session_id)
            .with_for_update()
        )
        if item is None:
            raise HTTPException(404)
        generated_draft = mark_stale_if_needed(generated_draft, item.version)
        notices = [format_draft_summary(generated_draft, include_missing=report_req.wants_missing)]
        interrupted, generation = True, generated_draft.metadata.generationMethod
    elif timeline_req is not None:
        target_lang = ctx.preferred_language or language(clean, ctx.language) or "en"
        generated_timeline = build_timeline(db, item)
        notices = [format_timeline_summary(generated_timeline, timeline_req, target_lang)]
        interrupted, generation = True, generated_timeline.extractionMethod
    elif evidence_req is not None:
        target_lang = ctx.preferred_language or language(clean, ctx.language) or "en"
        if target_lang not in {"en", "ta", "ta-Latn"}:
            target_lang = "en"
        generated_evidence = build_evidence_summary(db, item, language=target_lang)
        notices = [format_evidence_summary(generated_evidence, evidence_req, target_lang)]
        interrupted, generation = True, generated_evidence.generationMethod
    elif review_req is not None:
        if review_req.kind == "delete":
            latest_record = db.scalar(
                select(ReportGeneration)
                .where(
                    ReportGeneration.incident_id == item.id,
                    ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
                )
                .order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc())
            )
            if latest_record is not None:
                generated_review = get_review(db, item, latest_record.id)
                notices = [
                    f"To delete persisted report {generated_review.reportReference or generated_review.reportId} "
                    "(v{rev}), open the Report Review panel and use the Delete report button with explicit confirmation. "
                    "Your incident conversation and evidence will remain available.".format(
                        rev=generated_review.reportRevision
                    )
                ]
            else:
                notices = ["No persisted report exists for this incident."]
            interrupted, generation = True, "controlled"
        else:
            target_lang = ctx.preferred_language or language(clean, ctx.language) or "en"
            if target_lang not in {"en", "ta", "ta-Latn"}:
                target_lang = "en"
            incident_id, owner_session_id = item.id, item.owner_session_id
            generated_review = create_or_get_review(db, item, language=target_lang, provider=provider)
            regen_conflict = None
            if review_req.kind == "regenerate":
                record = db.scalar(
                    select(ReportGeneration).where(
                        ReportGeneration.id == generated_review.reportId,
                        ReportGeneration.incident_id == incident_id,
                        ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
                    )
                )
                if record is not None:
                    try:
                        generated_review = regenerate_review(
                            db,
                            db.get(Incident, incident_id),
                            record,
                            ReportRegenerateRequest(
                                expectedReportRevision=generated_review.reportRevision,
                                sections=["all"],
                                overwriteManualEdits=False,
                            ),
                            provider=provider,
                        )
                    except ReviewConflictError as exc:
                        regen_conflict = str(exc)
            item = db.scalar(
                select(Incident)
                .where(Incident.id == incident_id, Incident.owner_session_id == owner_session_id)
                .with_for_update()
            )
            if item is None:
                raise HTTPException(404)
            notices = [format_review_summary(generated_review, review_req, regenerate_conflict=regen_conflict)]
            interrupted, generation = True, generated_review.content.metadata.generationMethod
    elif fact_correction_applied:
        # Acknowledge the validated value directly. Do not hold the incident
        # lock through generation or risk changing a financial fact in prose.
        notices = [f"I’ve updated your reported loss to INR {validated_loss.amount:.2f}."]
        interrupted, generation = True, "incident_record"
        if goal.lang=="ta":
            notices = [f"நீங்கள் தெரிவித்த இழப்பை INR {validated_loss.amount:.2f} எனத் திருத்தினேன்."]
        elif goal.lang=="ta-Latn":
            notices = [f"Neenga sonna loss amount INR {validated_loss.amount:.2f} nu maathitten."]
    elif confirm:
        notices, interrupted = route(agent, db, ctx, clean, key or str(uuid4()), confirm)
        notices = [local_notice(n, ctx) for n in notices]
        generation = "controlled"
    else:
        notices, interrupted, generation = orchestrate(
            provider, agent, db, item, ctx, clean, key or str(uuid4()), used_sections, goal
        )
    # The composer can return one generated answer followed by controlled intake questions.
    outcomes = [generation if index == 0 else "controlled"
                for index in range(len(notices))]
    if redacted:
        outcomes.insert(0, "controlled" if provider else None)
        notices.insert(0, 'Sensitive values were removed. Please do not share credentials, tokens, or recovery codes.')
    if not memory_reply and pdf_req is None and generated_draft is None and generated_timeline is None and generated_evidence is None and generated_review is None and not fact_correction_applied:
        # Conversation-only state (language, topics, pending prompts) must
        # not stale an approved report. Persist material changes as usual.
        current = snapshot(ctx)
        if any(initial_context.get(k) != current.get(k) for k in
               ("facts", "category", "category_confirmed", "last_suggestion", "corrected_fields")):
            persist_context(db, item, ctx)
        elif current != initial_context or not item.conversation_context:
            item.conversation_context = current
    if goal.reference == "denied_loss" and not redacted:
        timings["reference_status"] = "denied"
    if fact_correction_applied and not generated_draft:
        timings.update(focus="financialLoss", reference_status="reported")
    timings["incident_revision"] = item.version
    elapsed_ms = round((monotonic() - started) * 1000)
    replies = []
    for index,(content, outcome) in enumerate(zip(notices, outcomes)):
        metadata = {"processing_ms": elapsed_ms, "privacy_filtered": redacted, **timings}
        if any(x is not None for x in (generated_draft, generated_timeline, generated_evidence, generated_review)):
            metadata["artifact"] = True
        if interrupted:
            metadata["guidance"] = True
        metadata["path"] = timings.get("path", outcome or "controlled")
        metadata["ollama"] = "generation_ms" in timings
        metadata["fallback"] = outcome in {"busy","timeout","unavailable","context_limit","invalid_text","wrong_language","unsupported_claim","unverified_source"} or (metadata["ollama"] and generation != "ollama")
        if outcome:
            metadata["generation"] = outcome
        if used_sections and index == int(redacted):
            metadata["sections"] = used_sections
        msg = Message(incident_id=item.id, role=MessageRole.assistant, kind=MessageKind.text,
                      content=content, turn_result=metadata, created_at=datetime.now(UTC))
        db.add(msg)
        db.flush()
        replies.append(message_json(msg))
    result = response(item, replies)
    if generated_draft is not None:
        result['reportDraft'] = generated_draft.model_dump(mode='json')
    if generated_timeline is not None:
        result['timeline'] = generated_timeline.model_dump(mode='json')
    if generated_evidence is not None:
        result['evidenceSummary'] = generated_evidence.model_dump(mode='json')
    if generated_review is not None:
        result['reportReview'] = generated_review.model_dump(mode='json')
    if key:
        user = Message(incident_id=item.id, role=MessageRole.user, kind=MessageKind.text, content=clean,
                       client_message_id=key, turn_result={'messages': replies, 'incident_revision': item.version}, created_at=received_at)
        db.add(user)
        result['userMessage'] = {'id': key, 'content': clean}
    db.commit()
    return result

@router.post('/{incident_id}/messages')
def send(incident_id: UUID, body: Turn, request: Request, res: Response, db: Session = Depends(get_session)):
    return process(request.app.state.agent, db, access(db, request, res, incident_id), body.content, body.clientMessageId, provider=request.app.state.generator)

@router.post('/{incident_id}/classification/confirm')
def confirm(incident_id: UUID, body: Confirmation, request: Request, res: Response, db: Session = Depends(get_session)):
    if not body.confirmedByUser: raise HTTPException(422)
    return process(request.app.state.agent, db, access(db, request, res, incident_id), '', confirm=body.category)

@router.patch('/{incident_id}')
def edit(incident_id: UUID, request: Request, res: Response, body: dict, db: Session = Depends(get_session)):
    from app.schemas.incidents import IncidentEditRequest
    from pydantic import ValidationError
    from fastapi.exceptions import RequestValidationError
    expected_version = body.pop('expectedVersion', None)
    try:
        edit = IncidentEditRequest.model_validate(sanitize_tree(body))
    except ValidationError as error:
        raise RequestValidationError(error.errors()) from None
    item = access(db, request, res, incident_id)
    if expected_version is not None and (type(expected_version) is not int or expected_version != item.version):
        raise HTTPException(409)
    expected = request.headers.get('if-match')
    if expected is not None and expected != str(item.version): raise HTTPException(409)
    ctx = restore(item.conversation_context or {})
    for key, value in edit.model_dump(mode='json', exclude_unset=True).items():
        if key == 'category':
            ctx.category = value['code'] if value else None
            ctx.category_confirmed = bool(value)
            ctx.category_method, ctx.category_confidence = "user", None
            ctx.facts.pop(key, None)
            continue
        if value is None or value == '' or value == []:
            ctx.facts.pop(key, None)
            continue
        ctx.facts[key] = Fact(value, AnswerStatus.PROVIDED, 'user-edit')
    request.app.state.agent.turn(ctx, '', 'user-edit')
    persist_context(db, item, ctx)
    result = represent(item)
    db.commit()
    return result

@router.delete('/{incident_id}', status_code=204)
def remove(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    db.delete(access(db, request, res, incident_id))
    db.commit()

@router.delete('/{incident_id}/messages')
def clear(incident_id: UUID, request: Request, res: Response, db: Session = Depends(get_session)):
    item = access(db, request, res, incident_id)
    db.execute(delete(Message).where(Message.incident_id == item.id))
    result = represent(item)
    db.commit()
    return result
