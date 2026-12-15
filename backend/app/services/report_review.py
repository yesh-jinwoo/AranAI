"""Phase 6.5 Report Review, Editing, Validation, Selective Regeneration, and Approval Service."""

from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.contracts import AnswerStatus, Fact
from app.agent.engine import restore
from app.agent.privacy import sanitize
from app.llm.composition import contains_directive
from app.models.domain import Incident, ReportGeneration
from app.schemas.report_draft import ReportDraft
from app.schemas.report_review import (
    ApprovedReportSnapshot,
    ReportApproveRequest,
    ReportLifecycleState,
    ReportListItem,
    ReportListResponse,
    ReportRegenerateRequest,
    ReportReviewResponse,
    ReportReviewUpdateRequest,
    ReportValidationResult,
    XSS_OR_UNSAFE,
)
from app.services.consolidation import consolidate
from app.services.conversations import persist_context
from app.services.evidence_summary import assign_reference_codes, build_evidence_summary
from app.services.report_composition import compose_report_draft
from app.services.timeline import build_timeline

REVIEW_GENERATOR_VERSION = "phase6-review-v1"
MAX_RETAINED_REPORTS_PER_INCIDENT = 5


def generate_report_reference(now: datetime, report_id: UUID) -> str:
    return f"ARAN-RPT-{now.year}-{report_id.hex[:6].upper()}"

MONEY_MENTION_RE = re.compile(r"(?:INR|Rs\.?|₹)\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", re.I)
ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
EVID_REF_RE = re.compile(r"\[(EVID-\d{3,})\]")


class ReviewConflictError(Exception):
    status_code = 409


class ReviewValidationError(Exception):
    status_code = 422


class ReviewNotFoundError(Exception):
    status_code = 404


def _evidence_revisions(incident: Incident) -> dict[str, int]:
    return {
        str(ev.id): int((ev.analysis or {}).get("revision", 0))
        for ev in sorted(incident.evidence, key=lambda e: str(e.id))
    }


def content_fingerprint(content_dict: dict) -> str:
    canonical = json.dumps(content_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _normalize_money_str(raw: str) -> str | None:
    try:
        val = Decimal(raw.replace(",", ""))
        return format(val, ".2f")
    except (InvalidOperation, ValueError):
        return None


def invalidate_if_stale(
    incident: Incident,
    snap: dict,
) -> tuple[bool, list[str], ReportLifecycleState]:
    """Compute live staleness without mutating approvedSnapshot; transition approved -> stale when needed."""
    reasons: list[str] = []
    if snap.get("sourceIncidentRevision") != incident.version:
        reasons.append("Incident details were updated after this report revision.")
    if snap.get("evidenceRevisions") != _evidence_revisions(incident):
        reasons.append("Evidence attachments or confirmed evidence fields changed after this report revision.")
    stale = bool(reasons)
    state: ReportLifecycleState = snap.get("lifecycleState", "draft")
    if stale and state in {"approved", "draft", "review_required", "editing"}:
        state = "stale"
    return stale, reasons, state


def validate_review(
    db: Session,
    incident: Incident,
    record: ReportGeneration,
) -> ReportValidationResult:
    """Validate report narrative consistency, safety, references, staleness, and conflicts."""
    snap = record.report_snapshot or {}
    errors: list[str] = []
    warnings: list[str] = []
    inconsistencies: list[str] = []

    try:
        content = ReportDraft.model_validate(snap.get("content"))
    except Exception:
        return ReportValidationResult(
            valid=False,
            errors=["Report draft content is malformed."],
            approvalEligible=False,
        )

    prose_texts = [
        content.title,
        content.executiveSummary,
        content.detailedNarrative,
        *content.missingAndConflicts.uncertaintyNotes,
    ]
    combined = "\n".join(prose_texts)
    if XSS_OR_UNSAFE.search(combined):
        errors.append("Unsafe HTML or script markup detected in report prose.")
    if contains_directive(combined):
        errors.append("Prompt-injection pattern detected in report prose.")
    if sanitize(combined)[1]:
        errors.append("Sensitive credentials or private tokens detected in report prose.")

    # Verify [EVID-xxx] references exist in current incident evidence inventory
    valid_evids = {ref_code for ref_code, _ in assign_reference_codes(db, incident.id, []).values()}
    for match in EVID_REF_RE.finditer(f"{content.executiveSummary}\n{content.detailedNarrative}"):
        if match.group(1) not in valid_evids:
            inconsistencies.append(f"Narrative references unknown evidence code [{match.group(1)}].")

    # Contradictory monetary amount check
    authorized_amounts: set[str] = set()
    if content.financialInformation.reportedLoss:
        authorized_amounts.add(content.financialInformation.reportedLoss.amount)
    for tx in content.financialInformation.confirmedTransactionAmounts:
        authorized_amounts.add(tx.amount.amount)
    if content.structuredDetails.description:
        for m in MONEY_MENTION_RE.finditer(content.structuredDetails.description):
            norm = _normalize_money_str(m.group(1))
            if norm:
                authorized_amounts.add(norm)

    if authorized_amounts:
        for m in MONEY_MENTION_RE.finditer(f"{content.executiveSummary}\n{content.detailedNarrative}"):
            norm = _normalize_money_str(m.group(1))
            if norm and norm not in authorized_amounts:
                inconsistencies.append(
                    f"Narrative states amount INR {norm} which contradicts authoritative financial facts."
                )

    # Contradictory ISO date check
    authorized_dates: set[str] = set()
    if content.structuredDetails.occurredAt and ISO_DATE_RE.fullmatch(content.structuredDetails.occurredAt):
        authorized_dates.add(content.structuredDetails.occurredAt)
    if content.structuredDetails.description:
        authorized_dates.update(ISO_DATE_RE.findall(content.structuredDetails.description))
    if content.timeline:
        for ev in content.timeline.events:
            if ev.occurredDate:
                authorized_dates.add(ev.occurredDate)
    for ref in content.preliminaryEvidenceReferences:
        for rv in ref.confirmedFields:
            if rv.key == "date" and isinstance(rv.value, str):
                authorized_dates.add(rv.value)

    if authorized_dates:
        for d_str in ISO_DATE_RE.findall(f"{content.executiveSummary}\n{content.detailedNarrative}"):
            if d_str not in authorized_dates:
                inconsistencies.append(
                    f"Narrative states date {d_str} which contradicts authoritative incident/evidence dates."
                )

    stale, reasons, _ = invalidate_if_stale(incident, snap)
    if stale:
        warnings.extend(reasons)

    conflicts_remaining = bool(
        content.missingAndConflicts.conflicts or content.financialInformation.hasAmountConflict
    )
    ack_conflicts = bool(snap.get("acknowledgeConflicts", False))
    if conflicts_remaining and not ack_conflicts:
        warnings.append("Unresolved conflicts remain; acknowledge conflicts or resolve them before approval.")

    valid = len(errors) == 0 and len(inconsistencies) == 0
    approval_eligible = valid and not stale and (not conflicts_remaining or ack_conflicts)
    return ReportValidationResult(
        valid=valid,
        errors=errors,
        warnings=warnings,
        inconsistencies=inconsistencies,
        conflictsRemaining=conflicts_remaining,
        approvalEligible=approval_eligible,
    )


def _to_response(
    db: Session,
    incident: Incident,
    record: ReportGeneration,
) -> ReportReviewResponse:
    snap = record.report_snapshot
    stale, reasons, state = invalidate_if_stale(incident, snap)
    validation = validate_review(db, incident, record)
    if not validation.valid and state != "stale":
        state = "validation_failed"

    content = ReportDraft.model_validate(snap["content"])
    if content.stale != stale:
        content = content.model_copy(update={"stale": stale})

    approved_snap = (
        ApprovedReportSnapshot.model_validate(snap["approvedSnapshot"])
        if snap.get("approvedSnapshot")
        else None
    )
    created_dt = record.generated_at
    if created_dt.tzinfo is None:
        created_dt = created_dt.replace(tzinfo=UTC)
    ref = record.report_reference or snap.get("reportReference") or generate_report_reference(created_dt, record.id)
    export_eligible = state == "approved" and not stale and validation.valid and approved_snap is not None
    return ReportReviewResponse(
        reportId=record.id,
        reportReference=ref,
        incidentId=incident.id,
        reportRevision=snap["reportRevision"],
        sourceIncidentRevision=snap["sourceIncidentRevision"],
        evidenceRevisions=snap["evidenceRevisions"],
        language=snap["language"],
        lifecycleState=state,
        stale=stale,
        exportEligible=export_eligible,
        stalenessReasons=reasons,
        manualEdits=list(snap.get("manualEdits", [])),
        validation=validation,
        content=content,
        approvedSnapshot=approved_snap,
        createdAt=created_dt,
        updatedAt=datetime.fromisoformat(snap["updatedAt"]),
        approvedAt=datetime.fromisoformat(snap["approvedAt"]) if snap.get("approvedAt") else None,
    )


def create_or_get_review(
    db: Session,
    incident: Incident,
    *,
    language: str | None = None,
    provider=None,
    force_new: bool = False,
    at: datetime | None = None,
) -> ReportReviewResponse:
    """Create a persistent reviewable ReportGeneration or return the latest existing one."""
    if not force_new:
        existing = db.scalar(
            select(ReportGeneration)
            .where(
                ReportGeneration.incident_id == incident.id,
                ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
            )
            .order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc())
        )
        if existing is not None:
            return _to_response(db, incident, existing)

    now = at or datetime.now(UTC)
    consolidated = consolidate(db, incident, at=now)
    target_lang = language or consolidated.preferredLanguage or "en"
    ev_revs = _evidence_revisions(incident)
    inc_id = incident.id
    inc_version = incident.version

    # Release DB lock before potential Ollama inference
    db.rollback()

    draft = compose_report_draft(
        db,
        consolidated,
        language=target_lang,
        provider=provider,
        current_revision=inc_version,
        at=now,
    )
    latest_incident = db.get(Incident, inc_id)
    if latest_incident is None:
        raise ReviewNotFoundError("Incident not found.")

    has_conflicts = bool(
        draft.missingAndConflicts.conflicts or draft.financialInformation.hasAmountConflict
    )
    initial_state: ReportLifecycleState = "review_required" if has_conflicts else "draft"

    prior_records = db.scalars(
        select(ReportGeneration)
        .where(
            ReportGeneration.incident_id == latest_incident.id,
            ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
        )
        .order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc())
    ).all()
    for idx, prior in enumerate(prior_records):
        if idx >= MAX_RETAINED_REPORTS_PER_INCIDENT - 1:
            db.delete(prior)
        else:
            p_snap = dict(prior.report_snapshot or {})
            p_snap["lifecycleState"] = "superseded"
            prior.report_snapshot = p_snap
            prior.lifecycle_status = "superseded"

    new_id = uuid4()
    report_ref = generate_report_reference(now, new_id)
    snap = {
        "reportReference": report_ref,
        "reportRevision": 1,
        "sourceIncidentRevision": inc_version,
        "evidenceRevisions": ev_revs,
        "language": draft.metadata.language,
        "lifecycleState": initial_state,
        "manualEdits": [],
        "acknowledgeConflicts": False,
        "content": draft.model_dump(mode="json"),
        "approvedSnapshot": None,
        "updatedAt": now.isoformat(),
        "approvedAt": None,
    }
    record = ReportGeneration(
        id=new_id,
        incident_id=latest_incident.id,
        report_reference=report_ref,
        report_revision=1,
        lifecycle_status=initial_state,
        approved_at=None,
        report_snapshot=snap,
        generator_version=REVIEW_GENERATOR_VERSION,
        generated_at=now,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _to_response(db, latest_incident, record)


def get_review(db: Session, incident: Incident, report_id: UUID) -> ReportReviewResponse:
    """Read-only retrieval of a report review with live staleness and validation."""
    record = db.scalar(
        select(ReportGeneration).where(
            ReportGeneration.id == report_id,
            ReportGeneration.incident_id == incident.id,
            ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
        )
    )
    if record is None:
        raise ReviewNotFoundError("Report review not found.")
    return _to_response(db, incident, record)


def update_review(
    db: Session,
    incident: Incident,
    record: ReportGeneration,
    patch: ReportReviewUpdateRequest,
    *,
    agent=None,
    at: datetime | None = None,
) -> ReportReviewResponse:
    """Apply allowlisted structured fact edits and/or narrative prose edits."""
    snap = dict(record.report_snapshot)
    if patch.expectedReportRevision != snap["reportRevision"]:
        raise ReviewConflictError("Report revision mismatch; refresh before saving.")
    if patch.expectedIncidentRevision != incident.version:
        raise ReviewConflictError("Incident revision mismatch; refresh before saving.")

    now = at or datetime.now(UTC)
    content = ReportDraft.model_validate(snap["content"])
    manual_edits = list(snap.get("manualEdits", []))

    if patch.facts is not None:
        ctx = restore(incident.conversation_context or {})
        fact_updates = patch.facts.model_dump(mode="json", exclude_unset=True)
        for key, value in fact_updates.items():
            if key == "category":
                ctx.category = value["code"] if value else None
                ctx.category_confirmed = bool(value)
                ctx.category_method, ctx.category_confidence = "user", None
                ctx.facts.pop(key, None)
            elif value is None or value == "" or value == []:
                ctx.facts.pop(key, None)
            else:
                ctx.facts[key] = Fact(value, AnswerStatus.PROVIDED, "user-edit")
        if agent is not None:
            agent.turn(ctx, "", "user-edit")
        persist_context(db, incident, ctx)

        # Deterministically refresh structured sections without overwriting manual prose edits
        fresh_consolidated = consolidate(db, incident, at=now)
        fresh_draft = compose_report_draft(
            db,
            fresh_consolidated,
            language=snap["language"],
            provider=None,
            current_revision=incident.version,
            at=now,
        )
        content = content.model_copy(
            update={
                "classification": fresh_draft.classification,
                "structuredDetails": fresh_draft.structuredDetails,
                "financialInformation": fresh_draft.financialInformation,
                "preliminaryEvidenceReferences": fresh_draft.preliminaryEvidenceReferences,
                "actionsTaken": fresh_draft.actionsTaken,
                "recommendedNextActions": fresh_draft.recommendedNextActions,
                "missingAndConflicts": fresh_draft.missingAndConflicts,
                "officialReferences": fresh_draft.officialReferences,
                "timeline": fresh_draft.timeline,
                "evidenceSummary": fresh_draft.evidenceSummary,
                "title": content.title if "title" in manual_edits else fresh_draft.title,
                "executiveSummary": content.executiveSummary if "executiveSummary" in manual_edits else fresh_draft.executiveSummary,
                "detailedNarrative": content.detailedNarrative if "detailedNarrative" in manual_edits else fresh_draft.detailedNarrative,
                "stale": False,
            }
        )

    if patch.narrative is not None:
        nar_updates = patch.narrative.model_dump(exclude_unset=True)
        content_updates: dict = {}
        for field in ("title", "executiveSummary", "detailedNarrative"):
            if field in nar_updates and nar_updates[field] is not None:
                content_updates[field] = nar_updates[field]
                if field not in manual_edits:
                    manual_edits.append(field)
        if "uncertaintyNotes" in nar_updates and nar_updates["uncertaintyNotes"] is not None:
            notes = [n.strip() for n in nar_updates["uncertaintyNotes"].splitlines() if n.strip()]
            content_updates["missingAndConflicts"] = content.missingAndConflicts.model_copy(
                update={"uncertaintyNotes": notes}
            )
            if "uncertaintyNotes" not in manual_edits:
                manual_edits.append("uncertaintyNotes")
        if "language" in nar_updates and nar_updates["language"] is not None:
            snap["language"] = nar_updates["language"]
            content_updates["metadata"] = content.metadata.model_copy(update={"language": nar_updates["language"]})
        if content_updates:
            content = content.model_copy(update=content_updates)

    if patch.acknowledgeConflicts is not None:
        snap["acknowledgeConflicts"] = patch.acknowledgeConflicts

    snap["reportRevision"] = snap["reportRevision"] + 1
    snap["sourceIncidentRevision"] = incident.version
    snap["evidenceRevisions"] = _evidence_revisions(incident)
    snap["manualEdits"] = manual_edits
    snap["content"] = content.model_dump(mode="json")
    snap["approvedSnapshot"] = None
    snap["approvedAt"] = None
    snap["updatedAt"] = now.isoformat()
    snap["lifecycleState"] = "editing"

    record.report_snapshot = dict(snap)
    validation = validate_review(db, incident, record)
    if not validation.valid:
        snap["lifecycleState"] = "validation_failed"
    elif validation.conflictsRemaining and not snap.get("acknowledgeConflicts"):
        snap["lifecycleState"] = "review_required"
    record.report_snapshot = dict(snap)
    record.report_revision = int(snap["reportRevision"])
    record.lifecycle_status = snap["lifecycleState"]
    record.approved_at = None
    db.commit()
    db.refresh(record)
    return _to_response(db, incident, record)


def regenerate_review(
    db: Session,
    incident: Incident,
    record: ReportGeneration,
    req: ReportRegenerateRequest,
    *,
    provider=None,
    at: datetime | None = None,
) -> ReportReviewResponse:
    """Selectively regenerate report sections while protecting manual edits unless overwriteManualEdits=True."""
    snap = dict(record.report_snapshot)
    if req.expectedReportRevision != snap["reportRevision"]:
        raise ReviewConflictError("Report revision mismatch; refresh before regenerating.")

    manual_edits = list(snap.get("manualEdits", []))
    sections = set(req.sections)
    if manual_edits and not req.overwriteManualEdits:
        conflicts_with_manual = (
            "all" in sections
            or ("summary" in sections and "executiveSummary" in manual_edits)
            or ("narrative" in sections and "detailedNarrative" in manual_edits)
        )
        if conflicts_with_manual:
            raise ReviewConflictError(
                "Manual edits exist on targeted sections; set overwriteManualEdits=True to overwrite."
            )

    now = at or datetime.now(UTC)
    target_lang = req.language or snap["language"]
    consolidated = consolidate(db, incident, at=now)
    ev_revs = _evidence_revisions(incident)
    inc_id = incident.id
    inc_version = incident.version

    need_prose = bool(sections & {"all", "summary", "narrative"})
    if need_prose:
        db.rollback()
        fresh_draft = compose_report_draft(
            db,
            consolidated,
            language=target_lang,
            provider=provider,
            current_revision=inc_version,
            at=now,
        )
        incident = db.get(Incident, inc_id)  # type: ignore[assignment]
        record = db.get(ReportGeneration, record.id)  # type: ignore[assignment]
        snap = dict(record.report_snapshot)
    else:
        fresh_draft = compose_report_draft(
            db,
            consolidated,
            language=target_lang,
            provider=None,
            current_revision=inc_version,
            at=now,
        )

    content = ReportDraft.model_validate(snap["content"])
    updates: dict = {
        "classification": fresh_draft.classification,
        "structuredDetails": fresh_draft.structuredDetails,
        "financialInformation": fresh_draft.financialInformation,
        "preliminaryEvidenceReferences": fresh_draft.preliminaryEvidenceReferences,
        "actionsTaken": fresh_draft.actionsTaken,
        "recommendedNextActions": fresh_draft.recommendedNextActions,
        "missingAndConflicts": fresh_draft.missingAndConflicts,
        "officialReferences": fresh_draft.officialReferences,
        "disclaimer": fresh_draft.disclaimer,
        "stale": False,
        "metadata": fresh_draft.metadata,
    }
    if "all" in sections:
        updates["title"] = fresh_draft.title
        updates["executiveSummary"] = fresh_draft.executiveSummary
        updates["detailedNarrative"] = fresh_draft.detailedNarrative
        updates["timeline"] = fresh_draft.timeline
        updates["evidenceSummary"] = fresh_draft.evidenceSummary
        manual_edits = []
    else:
        if "summary" in sections:
            updates["executiveSummary"] = fresh_draft.executiveSummary
            manual_edits = [m for m in manual_edits if m != "executiveSummary"]
        if "narrative" in sections:
            updates["detailedNarrative"] = fresh_draft.detailedNarrative
            manual_edits = [m for m in manual_edits if m != "detailedNarrative"]
        if "timeline" in sections:
            updates["timeline"] = build_timeline(db, incident, at=now, consolidated=consolidated)
        if "evidence" in sections:
            updates["evidenceSummary"] = build_evidence_summary(
                db, incident, language=target_lang, consolidated=consolidated, at=now
            )

    content = content.model_copy(update=updates)
    has_conflicts = bool(
        content.missingAndConflicts.conflicts or content.financialInformation.hasAmountConflict
    )

    snap["reportRevision"] = snap["reportRevision"] + 1
    snap["sourceIncidentRevision"] = inc_version
    snap["evidenceRevisions"] = ev_revs
    snap["language"] = fresh_draft.metadata.language
    snap["manualEdits"] = manual_edits
    snap["content"] = content.model_dump(mode="json")
    snap["approvedSnapshot"] = None
    snap["approvedAt"] = None
    snap["updatedAt"] = now.isoformat()
    snap["lifecycleState"] = "review_required" if has_conflicts else "draft"

    record.report_snapshot = snap
    record.report_revision = int(snap["reportRevision"])
    record.lifecycle_status = snap["lifecycleState"]
    record.approved_at = None
    db.commit()
    db.refresh(record)
    return _to_response(db, incident, record)


def approve_review(
    db: Session,
    incident: Incident,
    record: ReportGeneration,
    req: ReportApproveRequest,
    *,
    at: datetime | None = None,
) -> ReportReviewResponse:
    """Validate and create an immutable ApprovedReportSnapshot with deterministic SHA-256 fingerprint."""
    snap = dict(record.report_snapshot)
    if req.expectedReportRevision != snap["reportRevision"]:
        raise ReviewConflictError("Report revision mismatch; refresh before approving.")
    if req.expectedIncidentRevision != incident.version:
        raise ReviewConflictError("Incident revision mismatch; refresh before approving.")
    if not req.acknowledgeReview:
        raise ReviewValidationError("acknowledgeReview must be True to approve the report.")

    if req.acknowledgeConflicts:
        snap["acknowledgeConflicts"] = True
        record.report_snapshot = dict(snap)

    stale, _, _ = invalidate_if_stale(incident, snap)
    if stale:
        raise ReviewConflictError("Cannot approve a stale report; regenerate or refresh first.")

    validation = validate_review(db, incident, record)
    if not validation.valid:
        raise ReviewValidationError(
            "Report failed validation: " + "; ".join(validation.errors + validation.inconsistencies)
        )
    if validation.conflictsRemaining and not req.acknowledgeConflicts:
        raise ReviewValidationError("Unresolved conflicts remain; acknowledge conflicts before approval.")

    now = at or datetime.now(UTC)
    content_dict = snap["content"]
    fingerprint = content_fingerprint(content_dict)
    approved_snap = ApprovedReportSnapshot(
        approvedReportId=uuid4(),
        incidentId=incident.id,
        reportRevision=snap["reportRevision"],
        sourceIncidentRevision=snap["sourceIncidentRevision"],
        evidenceRevisions=snap["evidenceRevisions"],
        language=snap["language"],
        content=ReportDraft.model_validate(content_dict),
        approvedAt=now,
        status="approved",
        contentFingerprint=fingerprint,
        validation=validation,
    )
    snap["lifecycleState"] = "approved"
    snap["approvedAt"] = now.isoformat()
    snap["updatedAt"] = now.isoformat()
    snap["approvedSnapshot"] = approved_snap.model_dump(mode="json")

    record.report_snapshot = dict(snap)
    record.report_revision = int(snap["reportRevision"])
    record.lifecycle_status = "approved"
    record.approved_at = now
    db.commit()
    db.refresh(record)
    return _to_response(db, incident, record)


def list_reviews(
    db: Session,
    incident: Incident,
    *,
    limit: int = 20,
) -> ReportListResponse:
    """Read-only listing of persisted reports for an authorized incident (newest first)."""
    bounded_limit = max(1, min(limit, 50))
    rows = db.scalars(
        select(ReportGeneration)
        .where(
            ReportGeneration.incident_id == incident.id,
            ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
        )
        .order_by(ReportGeneration.generated_at.desc(), ReportGeneration.id.desc())
        .limit(bounded_limit)
    ).all()
    items: list[ReportListItem] = []
    for row in rows:
        snap = row.report_snapshot or {}
        stale, _, state = invalidate_if_stale(incident, snap)
        created_dt = row.generated_at
        if created_dt.tzinfo is None:
            created_dt = created_dt.replace(tzinfo=UTC)
        ref = row.report_reference or snap.get("reportReference") or generate_report_reference(created_dt, row.id)
        content_dict = snap.get("content") or {}
        cls = content_dict.get("classification") or {}
        category = cls.get("categoryLabel") or cls.get("suggestedLabel")
        approved_at = datetime.fromisoformat(snap["approvedAt"]) if snap.get("approvedAt") else row.approved_at
        if approved_at and approved_at.tzinfo is None:
            approved_at = approved_at.replace(tzinfo=UTC)
        export_eligible = state == "approved" and not stale and bool(snap.get("approvedSnapshot"))
        items.append(
            ReportListItem(
                reportId=row.id,
                reportReference=ref,
                reportRevision=int(snap.get("reportRevision", row.report_revision)),
                sourceIncidentRevision=int(snap.get("sourceIncidentRevision", 1)),
                category=category,
                language=snap.get("language", "en"),
                lifecycleState=state,
                stale=stale,
                exportEligible=export_eligible,
                createdAt=created_dt,
                updatedAt=datetime.fromisoformat(snap["updatedAt"]) if snap.get("updatedAt") else created_dt,
                approvedAt=approved_at,
            )
        )
    return ReportListResponse(items=items, total=len(items))


def delete_review(db: Session, incident: Incident, report_id: UUID) -> None:
    """Delete a single persisted report record while preserving the incident and evidence."""
    record = db.scalar(
        select(ReportGeneration).where(
            ReportGeneration.id == report_id,
            ReportGeneration.incident_id == incident.id,
            ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
        )
    )
    if record is None:
        raise ReviewNotFoundError("Report not found.")
    db.delete(record)
    db.commit()
