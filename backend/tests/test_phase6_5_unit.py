"""Phase 6.5 Report Review, Editing, Validation, Selective Regeneration, and Approval unit tests."""

from datetime import UTC, datetime
import json
from uuid import uuid4

from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from app.agent.contracts import AnswerStatus, Fact
from app.agent.engine import restore
from app.knowledge.ingest import CATALOG, ingest
from app.models.domain import (
    AnonymousSession,
    Evidence,
    EvidenceScanStatus,
    Incident,
    ReportGeneration,
)
from app.schemas.report_review import (
    EditableNarrativePatch,
    ReportApproveRequest,
    ReportRegenerateRequest,
    ReportReviewResponse,
    ReportReviewUpdateRequest,
    StructuredFactPatch,
)
from app.services.conversations import persist_context
from app.services.report_review import (
    ReviewConflictError,
    ReviewValidationError,
    approve_review,
    create_or_get_review,
    get_review,
    regenerate_review,
    update_review,
)


def _seed_incident(db: Session, *, with_conflict: bool = False) -> Incident:
    ingest(db, json.loads(CATALOG.read_text()))
    now = datetime(2026, 12, 10, 9, 0, 0, tzinfo=UTC)
    sess = AnonymousSession(
        id=uuid4(),
        secret_hash=f"hash-{uuid4()}",
        expires_at=datetime(2026, 12, 31, tzinfo=UTC),
    )
    db.add(sess)
    inc = Incident(
        id=uuid4(),
        owner_session_id=sess.id,
        reference=f"ARAN-{str(uuid4())[:8]}",
        version=1,
        conversation_context={},
        created_at=now,
        updated_at=now,
    )
    db.add(inc)
    db.flush()

    ctx = restore({})
    ctx.category = "upi_fraud"
    ctx.category_confirmed = True
    ctx.category_method = "user"
    ctx.facts["description"] = Fact("Unauthorized UPI debit on PhonePe.", AnswerStatus.PROVIDED, "m1")
    ctx.facts["occurredAt"] = Fact("2026-12-08", AnswerStatus.PROVIDED, "m1")
    ctx.facts["platform"] = Fact("PhonePe", AnswerStatus.PROVIDED, "m1")
    ctx.facts["financialLoss"] = Fact({"amount": "4200.00", "currency": "INR"}, AnswerStatus.PROVIDED, "m1")

    ev_amount = "1500.00" if with_conflict else "4200.00"
    ev = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-001",
        file_name="receipt.png",
        storage_key="k-1",
        mime_type="image/png",
        size_bytes=500,
        scan_status=EvidenceScanStatus.clean,
        analysis={
            "methods": ["ocr"],
            "revision": 1,
            "readable": True,
            "fields": [
                {"key": "amount", "value": ev_amount, "confirmed": True, "method": "ocr", "page": 1},
                {"key": "date", "value": "2026-12-08", "confirmed": True, "method": "ocr", "page": 1},
            ],
        },
    )
    db.add(ev)
    persist_context(db, inc, ctx)
    db.commit()
    db.refresh(inc)
    return inc


@pytest.mark.parametrize(
    "protected_field",
    [
        "owner_id",
        "session_id",
        "incident_id",
        "approved",
        "approval_timestamp",
        "internal_evidence_id",
        "sha256",
        "source_revision",
        "classification_confidence",
    ],
)
def test_protected_fields_rejected_by_schema(protected_field):
    with pytest.raises(ValidationError):
        StructuredFactPatch.model_validate({protected_field: "tamper"})
    with pytest.raises(ValidationError):
        ReportReviewResponse.model_validate({"unexpected": 1})


def test_xss_and_secrets_rejected_in_narrative_patch():
    with pytest.raises(ValidationError):
        EditableNarrativePatch(title="<script>alert(1)</script>Draft")
    with pytest.raises(ValidationError):
        EditableNarrativePatch(executiveSummary="My password 'secret123' was entered on the site.")


def test_lifecycle_edit_facts_preserve_manual_narrative_and_detect_contradictions(db):
    inc = _seed_incident(db)
    review = create_or_get_review(db, inc, language="en", provider=None)
    assert review.lifecycleState == "draft"
    assert review.reportRevision == 1
    assert review.stale is False

    record = db.get(ReportGeneration, review.reportId)
    assert record is not None

    # 1. Edit narrative prose manually
    edited = update_review(
        db,
        inc,
        record,
        ReportReviewUpdateRequest(
            expectedReportRevision=review.reportRevision,
            expectedIncidentRevision=inc.version,
            narrative=EditableNarrativePatch(
                executiveSummary="Confirmed INR 4200.00 unauthorized UPI debit on 2026-12-08 via PhonePe [EVID-001]."
            ),
        ),
    )
    assert edited.reportRevision == 2
    assert edited.lifecycleState == "editing"
    assert "executiveSummary" in edited.manualEdits
    assert edited.validation.valid is True

    # 2. Update structured fact (platform) -> manual executiveSummary is preserved!
    fact_edited = update_review(
        db,
        inc,
        record,
        ReportReviewUpdateRequest(
            expectedReportRevision=edited.reportRevision,
            expectedIncidentRevision=inc.version,
            facts=StructuredFactPatch(platform="Google Pay"),
        ),
    )
    assert fact_edited.content.structuredDetails.platform == "Google Pay"
    assert fact_edited.content.executiveSummary == edited.content.executiveSummary
    assert "executiveSummary" in fact_edited.manualEdits

    # 3. Contradictory narrative edit (wrong amount + unknown EVID-999) -> validation_failed
    bad_edit = update_review(
        db,
        inc,
        record,
        ReportReviewUpdateRequest(
            expectedReportRevision=fact_edited.reportRevision,
            expectedIncidentRevision=inc.version,
            narrative=EditableNarrativePatch(
                detailedNarrative="Lost INR 99999.00 on 2025-01-01 as shown in [EVID-999]."
            ),
        ),
    )
    assert bad_edit.validation.valid is False
    assert bad_edit.lifecycleState == "validation_failed"
    assert len(bad_edit.validation.inconsistencies) >= 2

    with pytest.raises(ReviewValidationError):
        approve_review(
            db,
            inc,
            record,
            ReportApproveRequest(
                expectedReportRevision=bad_edit.reportRevision,
                expectedIncidentRevision=inc.version,
                acknowledgeReview=True,
            ),
        )


def test_selective_regeneration_protects_manual_edits(db):
    inc = _seed_incident(db)
    review = create_or_get_review(db, inc, language="en", provider=None)
    record = db.get(ReportGeneration, review.reportId)

    edited = update_review(
        db,
        inc,
        record,
        ReportReviewUpdateRequest(
            expectedReportRevision=review.reportRevision,
            expectedIncidentRevision=inc.version,
            narrative=EditableNarrativePatch(
                executiveSummary="Manual summary for INR 4200.00 on 2026-12-08."
            ),
        ),
    )

    # Refuses to overwrite manual edit on summary unless overwriteManualEdits=True
    with pytest.raises(ReviewConflictError):
        regenerate_review(
            db,
            inc,
            record,
            ReportRegenerateRequest(
                expectedReportRevision=edited.reportRevision,
                sections=["all"],
                overwriteManualEdits=False,
            ),
        )

    # Regenerating timeline only preserves manual executiveSummary
    tl_regen = regenerate_review(
        db,
        inc,
        record,
        ReportRegenerateRequest(
            expectedReportRevision=edited.reportRevision,
            sections=["timeline"],
            overwriteManualEdits=False,
        ),
    )
    assert tl_regen.content.executiveSummary == "Manual summary for INR 4200.00 on 2026-12-08."
    assert "executiveSummary" in tl_regen.manualEdits

    # Overwrite with overwriteManualEdits=True clears manualEdits
    full_regen = regenerate_review(
        db,
        inc,
        record,
        ReportRegenerateRequest(
            expectedReportRevision=tl_regen.reportRevision,
            sections=["all"],
            overwriteManualEdits=True,
        ),
    )
    assert full_regen.manualEdits == []


def test_approval_conflict_gating_fingerprint_and_staleness_invalidation(db):
    inc = _seed_incident(db, with_conflict=True)
    review = create_or_get_review(db, inc, language="en", provider=None)
    assert review.lifecycleState == "review_required"
    assert review.validation.conflictsRemaining is True
    record = db.get(ReportGeneration, review.reportId)

    # Unacknowledged review -> rejected
    with pytest.raises(ReviewValidationError):
        approve_review(
            db,
            inc,
            record,
            ReportApproveRequest(
                expectedReportRevision=review.reportRevision,
                expectedIncidentRevision=inc.version,
                acknowledgeReview=False,
                acknowledgeConflicts=True,
            ),
        )

    # Unacknowledged conflicts -> rejected
    with pytest.raises(ReviewValidationError):
        approve_review(
            db,
            inc,
            record,
            ReportApproveRequest(
                expectedReportRevision=review.reportRevision,
                expectedIncidentRevision=inc.version,
                acknowledgeReview=True,
                acknowledgeConflicts=False,
            ),
        )

    # Valid approval -> immutable snapshot with deterministic SHA-256 fingerprint
    approved = approve_review(
        db,
        inc,
        record,
        ReportApproveRequest(
            expectedReportRevision=review.reportRevision,
            expectedIncidentRevision=inc.version,
            acknowledgeReview=True,
            acknowledgeConflicts=True,
        ),
    )
    assert approved.lifecycleState == "approved"
    assert approved.approvedSnapshot is not None
    assert len(approved.approvedSnapshot.contentFingerprint) == 64

    # Incident version changes -> live get_review transitions lifecycleState to stale without mutating approvedSnapshot
    inc.version += 1
    db.commit()
    stale_view = get_review(db, inc, approved.reportId)
    assert stale_view.stale is True
    assert stale_view.lifecycleState == "stale"
    assert stale_view.approvedSnapshot is not None
    assert stale_view.approvedSnapshot.contentFingerprint == approved.approvedSnapshot.contentFingerprint

    # Approving stale report -> 409 ReviewConflictError
    with pytest.raises(ReviewConflictError):
        approve_review(
            db,
            inc,
            record,
            ReportApproveRequest(
                expectedReportRevision=approved.reportRevision,
                expectedIncidentRevision=inc.version,
                acknowledgeReview=True,
                acknowledgeConflicts=True,
            ),
        )
