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
from app.services.incident_recall import record_answer
from app.db.session import get_session
from app.models.domain import AnonymousSession, Incident, Message, MessageRole, MessageKind
from app.schemas.common import APIModel
from app.schemas.incidents import CreateIncidentRequest, CategoryCode
from app.services.ownership import owner
from app.services.conversations import represent, persist_context, response, message_json
from app.agent.engine import restore
from app.agent.intent import (
    EvidenceRequest,
    ReportReviewRequest,
    TimelineRequest,
    parse_evidence_request,
    parse_fact_correction,
    parse_pdf_download_request,
    parse_report_request,
    parse_report_review_request,
    parse_timeline_request,
)
from app.agent.privacy import sanitize, sanitize_tree
from app.agent.contracts import Fact, AnswerStatus
from app.llm.composition import INJECTION
from app.llm.followup import intent as followup_intent, output_language
from app.llm.language import language, LANGUAGE_ACK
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
    received_at = datetime.now(UTC)
    clean, redacted = sanitize(text)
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
    can_match_nl = not confirm and not INJECTION.search(clean)
    pdf_req = parse_pdf_download_request(clean) if can_match_nl else None
    report_req = parse_report_request(clean) if (pdf_req is None and can_match_nl) else None
    timeline_req = parse_timeline_request(clean) if (pdf_req is None and report_req is None and can_match_nl) else None
    evidence_req = parse_evidence_request(clean) if (pdf_req is None and report_req is None and timeline_req is None and can_match_nl) else None
    review_req = parse_report_review_request(clean) if (pdf_req is None and report_req is None and timeline_req is None and evidence_req is None and can_match_nl) else None
    fact_correction = parse_fact_correction(clean) if (pdf_req is None and report_req is None and timeline_req is None and evidence_req is None and review_req is None and can_match_nl) else None
    if can_match_nl and followup_intent(clean) == "language":
        lang = output_language(clean, ctx, "language")
        notices, interrupted, generation = [LANGUAGE_ACK[lang]], True, "language_preference"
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
    elif report_req is not None:
        target_lang = report_req.language or ctx.preferred_language or language(clean, ctx.language) or "en"
        if target_lang not in {"en", "ta", "ta-Latn"}:
            target_lang = "en"
        consolidated_snapshot = consolidate(db, item)
        incident_id, owner_session_id = item.id, item.owner_session_id
        db.rollback()
        generated_draft = compose_report_draft(
            db,
            consolidated_snapshot,
            language=target_lang,
            provider=provider,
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
    elif fact_correction is not None:
        validated_loss = FinancialLoss.model_validate(fact_correction["financialLoss"])
        ctx.facts["financialLoss"] = Fact(validated_loss.model_dump(mode="json"), AnswerStatus.PROVIDED, key or "chat-correction")
        persist_context(db, item, ctx)
        fact_correction_applied = True
        notices = [f"Updated reported financial loss to INR {validated_loss.amount:.2f} without restarting the questionnaire."]
        interrupted, generation = True, "incident_record"
    else:
        answer = record_answer(db, item, ctx, clean) if not confirm else None
        if answer is not None:
            notices, interrupted, generation = [answer], True, "incident_record"
        elif provider and not confirm:
            from app.llm.turn import respond
            from app.llm.memory import load
            memory = load(db,item,ctx,provider.settings)
            notices, interrupted, generation = respond(provider, agent, db, ctx, clean, key or str(uuid4()), memory, used_sections)
        else:
            notices, interrupted = route(agent, db, ctx, clean, key or str(uuid4()), confirm)
    # The composer can return one generated answer followed by controlled intake questions.
    outcomes = [generation if index == 0 or generation != "ollama" else "controlled"
                for index in range(len(notices))]
    if redacted:
        outcomes.insert(0, "controlled" if provider else None)
        notices.insert(0, 'Sensitive values were removed. Please do not share credentials, tokens, or recovery codes.')
    if pdf_req is None and generated_draft is None and generated_timeline is None and generated_evidence is None and generated_review is None and not fact_correction_applied:
        persist_context(db, item, ctx)
    replies = []
    for index,(content, outcome) in enumerate(zip(notices, outcomes)):
        msg = Message(incident_id=item.id, role=MessageRole.assistant, kind=MessageKind.text, content=content, turn_result={**({"guidance": True} if interrupted else {}), **({"generation": outcome} if outcome else {}), **({"sections": used_sections} if used_sections and index == int(redacted) else {})} or None, created_at=datetime.now(UTC))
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
                       client_message_id=key, turn_result={'messages': replies}, created_at=received_at)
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
