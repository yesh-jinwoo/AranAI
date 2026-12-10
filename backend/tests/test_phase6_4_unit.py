"""Phase 6.4 Intelligent Evidence Summary and Reference Management unit tests."""

from datetime import UTC, datetime
import hashlib
import io
import json
from threading import BoundedSemaphore
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
from sqlalchemy.orm import Session

from app.agent.contracts import State
from app.db.session import get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.llm.provider import GenerationError
from app.models.domain import (
    AnonymousSession,
    Evidence,
    EvidenceScanStatus,
    Incident,
)
from app.schemas.consolidated import (
    Assessment,
    AttachmentFacts,
    Completeness,
    ConsolidatedIncident,
    Discrepancy,
    IncidentFact,
    Money,
    ReviewedValue,
)
from app.schemas.evidence_summary import (
    EvidenceCompleteness,
    EvidenceIntegrity,
    EvidenceItemSummary,
    EvidenceSummaryResponse,
)
from app.services.evidence_summary import _safe_display_name, build_evidence_summary
from app.services.report_composition import compose_report_draft
from app.services.timeline import build_timeline


class StubProvider:
    def __init__(self, response=None, error=None, llm_enabled=True):
        self.settings = SimpleNamespace(llm_enabled=llm_enabled, llm_timeout=10, llm_max_tokens=128)
        self.slots = BoundedSemaphore(1)
        self.response = response
        self.error = error

    def infer(self, system, data, schema, deadline, tokens):
        if self.error:
            raise GenerationError(self.error)
        return self.response


def _create_db_incident(db: Session) -> Incident:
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
    return inc


def _make_consolidated(
    incident_id,
    *,
    evidence: list[AttachmentFacts] | None = None,
    conflicts: list[Discrepancy] | None = None,
) -> ConsolidatedIncident:
    now = datetime(2026, 12, 10, 9, 0, 0, tzinfo=UTC)
    return ConsolidatedIncident(
        incidentId=incident_id,
        revision=2,
        createdAt=now,
        updatedAt=now,
        status="draft_ready",
        consolidatedAt=now,
        state=State.READY,
        preferredLanguage="en",
        classification=Assessment(
            suggestedFamily="financial_fraud",
            suggested="upi_fraud",
            confirmed="upi_fraud",
            confirmationStatus="confirmed",
            method="user",
        ),
        facts={
            "description": IncidentFact(value="Unauthorized UPI debit on PhonePe.", origin="user", status="provided"),
            "occurredAt": IncidentFact(value="2026-12-08", origin="user", status="provided", precision="date"),
            "financialLoss": IncidentFact(value=Money(amount="4200.00", currency="INR"), origin="user", status="provided"),
            "platform": IncidentFact(value="PhonePe", origin="user", status="provided"),
        },
        evidence=evidence or [],
        conflicts=conflicts or [],
        verifiedGuidanceSections=[],
        guidanceGiven=[],
        completeness=Completeness(
            available=["description", "occurredAt", "financialLoss", "platform"],
            essentialMissing=[],
            optionalMissing=[],
            unknown=[],
            skipped=[],
            unconfirmed=[],
            notApplicable=[],
            followUpQuestions=[],
            draftReady=True,
            reasons=[],
        ),
    )


def test_evidence_summary_schemas_forbid_extra():
    for cls in (EvidenceSummaryResponse, EvidenceItemSummary, EvidenceCompleteness, EvidenceIntegrity):
        with pytest.raises(ValidationError):
            cls.model_validate({"unexpected": 1})


def test_stable_evid_reference_allocation_and_no_reuse_on_delete(app, tmp_path, monkeypatch):
    monkeypatch.setenv("ARAN_OCR_ROOT", str(tmp_path))
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        r1 = client.post(
            f"/api/v1/incidents/{inc_id}/evidence",
            files={"file": ("receipt1.txt", io.BytesIO(b"Amount: INR 4200\nDate: 2026-12-08\n"), "text/plain")},
        )
        assert r1.status_code == 201
        ev1 = r1.json()["evidence"]
        assert ev1["referenceCode"] == "EVID-001"

        r2 = client.post(
            f"/api/v1/incidents/{inc_id}/evidence",
            files={"file": ("receipt2.txt", io.BytesIO(b"Amount: INR 1500\nDate: 2026-12-09\n"), "text/plain")},
        )
        assert r2.status_code == 201
        ev2 = r2.json()["evidence"]
        assert ev2["referenceCode"] == "EVID-002"

        # Delete EVID-002; next upload must get EVID-003 (never reuse EVID-002)
        del_resp = client.delete(f"/api/v1/incidents/{inc_id}/evidence/{ev2['id']}")
        assert del_resp.status_code == 204

        r3 = client.post(
            f"/api/v1/incidents/{inc_id}/evidence",
            files={"file": ("receipt3.txt", io.BytesIO(b"Amount: INR 900\n"), "text/plain")},
        )
        assert r3.status_code == 201
        assert r3.json()["evidence"]["referenceCode"] == "EVID-003"


def test_summary_sanitization_unconfirmed_ocr_conflicts_and_duplicates(db):
    inc = _create_db_incident(db)
    sha_a = hashlib.sha256(b"file-a").hexdigest()
    sha_b = hashlib.sha256(b"file-b").hexdigest()

    ev1 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-001",
        file_name="../../<script>alert(1)</script>OTP_654321_receipt.png",
        storage_key="secret-storage-key-1",
        mime_type="image/png",
        size_bytes=1234,
        scan_status=EvidenceScanStatus.clean,
        analysis={"methods": ["ocr"], "revision": 1, "sha256": sha_a, "readable": True},
    )
    ev2 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-002",
        file_name="duplicate_same_hash.png",
        storage_key="secret-storage-key-2",
        mime_type="image/png",
        size_bytes=1234,
        scan_status=EvidenceScanStatus.clean,
        analysis={"methods": ["ocr"], "revision": 0, "sha256": sha_a, "readable": True},
    )
    ev3 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-003",
        file_name="similar_tx_different_hash.png",
        storage_key="secret-storage-key-3",
        mime_type="image/png",
        size_bytes=2000,
        scan_status=EvidenceScanStatus.clean,
        analysis={"methods": ["ocr"], "revision": 1, "sha256": sha_b, "readable": True},
    )
    db.add_all([ev1, ev2, ev3])
    db.flush()

    consolidated = _make_consolidated(
        inc.id,
        evidence=[
            AttachmentFacts(
                id=ev1.id,
                mimeType="image/png",
                sha256=sha_a,
                confirmed=[
                    ReviewedValue(key="amount", value=Money(amount="1500.00", currency="INR"), method="ocr"),
                    ReviewedValue(key="date", value="2026-12-08", method="ocr"),
                ],
                pendingCount=2,
                confirmationStatus="partial",
            ),
            AttachmentFacts(
                id=ev2.id,
                mimeType="image/png",
                sha256=sha_a,
                confirmed=[],
                pendingCount=1,
                confirmationStatus="unconfirmed",
                duplicateOf=ev1.id,
            ),
            AttachmentFacts(
                id=ev3.id,
                mimeType="image/png",
                sha256=sha_b,
                confirmed=[
                    ReviewedValue(key="amount", value=Money(amount="1500.00", currency="INR"), method="ocr"),
                    ReviewedValue(key="date", value="2026-12-08", method="ocr"),
                ],
                pendingCount=0,
                confirmationStatus="confirmed",
            ),
        ],
        conflicts=[
            Discrepancy(
                field="financialLoss",
                evidenceId=ev1.id,
                evidenceField="amount",
                reason="Reported loss differs from this transaction.",
            )
        ],
    )
    tl = build_timeline(db, inc, consolidated=consolidated)
    summary = build_evidence_summary(db, inc, language="en", consolidated=consolidated, timeline=tl)

    assert len(summary.inventory) == 3
    item1, item2, item3 = summary.inventory
    assert item1.referenceCode == "EVID-001"
    assert "<script>" not in item1.displayName
    assert ".." not in item1.displayName
    assert _safe_display_name("login_log_token=secret123456.txt", "EVID-009") != "login_log_token=secret123456.txt"
    assert "secret123456" not in _safe_display_name("login_log_token=secret123456.txt", "EVID-009")
    assert item1.lifecycleState == "partially_confirmed"
    assert item1.pendingCount == 2
    assert any(fl.relationship == "conflicts_with" for fl in item1.factLinks)
    assert len(item1.timelineLinks) == 1
    assert item1.integrity.algorithm == "SHA-256"
    assert "does not prove authenticity" in item1.integrity.note

    # Duplicate checks
    assert item2.duplicateOf == ev1.id
    assert item2.lifecycleState == "awaiting_confirmation"
    assert any(pd.referenceCode == "EVID-003" for pd in item1.potentialDuplicates)
    assert any(pd.referenceCode == "EVID-001" for pd in item3.potentialDuplicates)

    # Storage keys never exposed
    dumped = json.dumps(summary.model_dump(mode="json"))
    assert "secret-storage-key" not in dumped
    assert "not independently authenticate" in summary.limitationsStatement

    # Timeline event carries EVID-xxx reference
    ev1_tl = [ev for ev in tl.events if ev.evidenceId == ev1.id]
    assert ev1_tl and ev1_tl[0].evidenceReferences == ["EVID-001"]


def test_evidence_summary_languages_and_ollama_fallback(db):
    inc = _create_db_incident(db)
    ev1 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-001",
        file_name="tx.png",
        storage_key="k1",
        mime_type="image/png",
        size_bytes=500,
        scan_status=EvidenceScanStatus.clean,
        analysis={"methods": ["ocr"], "revision": 1, "readable": True},
    )
    db.add(ev1)
    db.flush()
    consolidated = _make_consolidated(
        inc.id,
        evidence=[
            AttachmentFacts(
                id=ev1.id,
                mimeType="image/png",
                confirmed=[ReviewedValue(key="amount", value=Money(amount="4200.00", currency="INR"), method="ocr")],
                pendingCount=0,
                confirmationStatus="confirmed",
            )
        ],
    )

    fr = build_evidence_summary(db, inc, language="fr", consolidated=consolidated)
    assert fr.language == "en"
    assert fr.generationMethod == "fallback_language"

    ta = build_evidence_summary(db, inc, language="ta", consolidated=consolidated)
    assert ta.language == "ta"
    assert "பயனர் உறுதிப்படுத்திய" in ta.inventory[0].description

    # Ollama hallucinating a URL is rejected -> fallback_validation
    bad_llm = StubProvider(response={"description": "Confirmed receipt at https://evil.example.com"})
    res_bad = build_evidence_summary(db, inc, language="en", provider=bad_llm, consolidated=consolidated)
    assert res_bad.generationMethod == "fallback_validation"
    assert "evil.example.com" not in res_bad.inventory[0].description

    # Valid Ollama description succeeds
    good_llm = StubProvider(response={"description": "EVID-001 is a user-confirmed transaction receipt for INR 4200.00."})
    res_good = build_evidence_summary(db, inc, language="en", provider=good_llm, consolidated=consolidated)
    assert res_good.generationMethod == "ollama"


def test_report_draft_includes_evidence_summary_and_inline_references(db):
    ingest(db, json.loads(CATALOG.read_text()))
    db.commit()
    inc = _create_db_incident(db)
    ev1 = Evidence(
        id=uuid4(),
        incident_id=inc.id,
        reference_code="EVID-001",
        file_name="tx.png",
        storage_key="k2",
        mime_type="image/png",
        size_bytes=500,
        scan_status=EvidenceScanStatus.clean,
        analysis={"methods": ["ocr"], "revision": 1, "readable": True},
    )
    db.add(ev1)
    db.flush()
    consolidated = _make_consolidated(
        inc.id,
        evidence=[
            AttachmentFacts(
                id=ev1.id,
                mimeType="image/png",
                confirmed=[ReviewedValue(key="amount", value=Money(amount="4200.00", currency="INR"), method="ocr")],
                pendingCount=0,
                confirmationStatus="confirmed",
            )
        ],
    )
    draft = compose_report_draft(db, consolidated, language="en", provider=None)
    assert draft.evidenceSummary is not None
    assert len(draft.evidenceSummary.inventory) == 1
    assert draft.evidenceSummary.inventory[0].referenceCode == "EVID-001"
    assert "[EVID-001]" in draft.detailedNarrative
