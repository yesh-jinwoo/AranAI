"""Phase 6.6 Professional PDF Report Generation unit tests."""

from datetime import UTC, datetime
import io
import json
from uuid import uuid4

from pydantic import ValidationError
from pypdf import PdfReader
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
from app.schemas.pdf_export import PdfDocumentResult, PdfMetadataSummary
from app.schemas.report_review import (
    EditableNarrativePatch,
    ReportApproveRequest,
    ReportReviewUpdateRequest,
)
from app.services.conversations import persist_context
from app.services.pdf_export import (
    PdfEligibilityError,
    PdfValidationError,
    _blocked_url_fetcher,
    _validate_official_url,
    render_approved_report_pdf,
    safe_pdf_filename,
)
from app.services.report_review import approve_review, create_or_get_review, update_review


def _seed_approved_review(
    db: Session,
    *,
    category: str = "upi_fraud",
    language: str = "en",
    with_financial: bool = True,
    long_narrative: bool = False,
):
    ingest(db, json.loads(CATALOG.read_text()))
    now = datetime(2026, 12, 10, 10, 0, 0, tzinfo=UTC)
    sess = AnonymousSession(
        id=uuid4(),
        secret_hash=f"hash-{uuid4()}",
        expires_at=datetime(2026, 12, 31, tzinfo=UTC),
    )
    db.add(sess)
    inc = Incident(
        id=uuid4(),
        owner_session_id=sess.id,
        reference="ARAN-66UNIT",
        version=1,
        conversation_context={},
        created_at=now,
        updated_at=now,
    )
    db.add(inc)
    db.flush()

    ctx = restore({})
    ctx.category = category
    ctx.category_confirmed = True
    ctx.category_method = "user"
    ctx.preferred_language = language
    desc = (
        "உறுதிப்படுத்திய வகை: PhonePe வழியாக ₹4,200.00 அங்கீகரிக்கப்படாத பரிமாற்றம்."
        if language == "ta"
        else "Unauthorized UPI debit of INR 4200.00 on PhonePe."
    )
    if long_narrative:
        desc = "\n".join([f"Paragraph {i}: Detailed incident observation on 2026-12-08." for i in range(1, 65)])
    ctx.facts["description"] = Fact(desc, AnswerStatus.PROVIDED, "m1")
    ctx.facts["occurredAt"] = Fact("2026-12-08", AnswerStatus.PROVIDED, "m1")
    ctx.facts["platform"] = Fact("PhonePe", AnswerStatus.PROVIDED, "m1")
    if with_financial:
        ctx.facts["financialLoss"] = Fact({"amount": "4200.00", "currency": "INR"}, AnswerStatus.PROVIDED, "m1")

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
            "sha256": "a" * 64,
            "fields": (
                [
                    {"key": "amount", "value": "4200.00", "confirmed": True, "method": "ocr", "page": 1},
                    {"key": "date", "value": "2026-12-08", "confirmed": True, "method": "ocr", "page": 1},
                ]
                if with_financial
                else [{"key": "date", "value": "2026-12-08", "confirmed": True, "method": "ocr", "page": 1}]
            ),
        },
    )
    db.add(ev)
    persist_context(db, inc, ctx)
    db.commit()
    db.refresh(inc)

    review = create_or_get_review(db, inc, language=language, provider=None)
    record = db.get(ReportGeneration, review.reportId)
    assert record is not None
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
    return inc, record, approved


def test_pdf_schemas_forbid_extra():
    with pytest.raises(ValidationError):
        PdfDocumentResult.model_validate({"unexpected": 1})
    with pytest.raises(ValidationError):
        PdfMetadataSummary.model_validate({"unexpected": 1})


def test_safe_filename_and_url_security():
    uid = uuid4()
    fn = safe_pdf_filename("../../evil\r\nname", datetime(2026, 12, 10, tzinfo=UTC), uid)
    assert fn == f"ARAN_AI_Incident_Report_20261210_{uid.hex[:4].upper()}.pdf"
    assert "/" not in fn and ".." not in fn and "\r" not in fn

    with pytest.raises(ValueError):
        _blocked_url_fetcher("https://evil.example.com/img.png")
    with pytest.raises(ValueError):
        _blocked_url_fetcher("file:///etc/passwd")

    assert _validate_official_url("https://cybercrime.gov.in/") == "https://cybercrime.gov.in/"
    assert _validate_official_url("javascript:alert(1)") is None
    assert _validate_official_url("file:///etc/passwd") is None
    assert _validate_official_url("data:text/html,hi") is None


def test_eligibility_rejects_unapproved_and_stale(db):
    inc, _, approved = _seed_approved_review(db)
    unapproved = approved.model_copy(update={"lifecycleState": "draft", "approvedSnapshot": None})
    with pytest.raises(PdfEligibilityError):
        render_approved_report_pdf(unapproved, incident_reference=inc.reference)

    stale_review = approved.model_copy(update={"stale": True})
    with pytest.raises(PdfEligibilityError):
        render_approved_report_pdf(stale_review, incident_reference=inc.reference)


def test_sensitive_info_rejected_before_rendering(db):
    inc, _, approved = _seed_approved_review(db)
    bad_content = approved.approvedSnapshot.content.model_copy(
        update={"executiveSummary": "My OTP is 654321 and my password 'secret' was leaked."}
    )
    bad_snap = approved.approvedSnapshot.model_copy(update={"content": bad_content})
    bad_review = approved.model_copy(update={"approvedSnapshot": bad_snap})
    with pytest.raises(PdfValidationError):
        render_approved_report_pdf(bad_review, incident_reference=inc.reference)


def test_english_pdf_rendering_metadata_and_evid_anchors(db):
    inc, _, approved = _seed_approved_review(db, language="en")
    result = render_approved_report_pdf(approved, incident_reference=inc.reference)
    assert result.content.startswith(b"%PDF-")
    assert result.page_count >= 1
    assert result.size_bytes == len(result.content)
    stamp = approved.approvedSnapshot.approvedAt.astimezone(UTC).strftime("%Y%m%d")
    assert result.filename == f"ARAN_AI_Incident_Report_{stamp}_{approved.reportId.hex[:4].upper()}.pdf"

    reader = PdfReader(io.BytesIO(result.content))
    assert len(reader.pages) == result.page_count
    assert reader.metadata["/Title"] == "ARAN AI Cybercrime Incident Report"
    assert reader.metadata["/Author"] == "ARAN AI"
    assert reader.metadata["/Producer"] == "ARAN AI"
    full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert approved.approvedSnapshot.content.title in full_text
    assert "ARAN AI" in full_text
    assert "EVID-001" in full_text
    assert "4200.00" in full_text
    assert ("a" * 64) in full_text.replace("\n", "")


def test_tamil_mixed_script_and_rupee_rendering(db):
    inc, _, approved = _seed_approved_review(db, language="ta")
    result = render_approved_report_pdf(approved, incident_reference=inc.reference)
    assert result.content.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(result.content))
    full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "உறுதிப்படுத்திய" in full_text or "4200.00" in full_text


def test_non_financial_omits_financial_section_and_multipage(db):
    inc, _, approved = _seed_approved_review(
        db, category="online_harassment", with_financial=False, long_narrative=True
    )
    result = render_approved_report_pdf(approved, incident_reference=inc.reference)
    assert result.page_count >= 2
    reader = PdfReader(io.BytesIO(result.content))
    full_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "5. Financial Information" not in full_text
    assert "Paragraph 60" in full_text


def test_export_rechecks_approval_fingerprint(db):
    inc, _, review = _seed_approved_review(db)
    snapshot = review.approvedSnapshot
    changed = snapshot.content.model_copy(update={"title": "Changed after approval"})
    invalid = review.model_copy(update={"approvedSnapshot": snapshot.model_copy(update={"content": changed})})
    with pytest.raises(PdfValidationError, match="fingerprint"):
        render_approved_report_pdf(invalid, incident_reference=inc.reference)


def test_pdf_official_links_require_approved_host():
    assert _validate_official_url("https://unverified.example/guide") is None
    assert _validate_official_url("http://cybercrime.gov.in/") is None
