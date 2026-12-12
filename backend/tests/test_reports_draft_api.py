import json
from threading import BoundedSemaphore
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.agent.intent import (
    parse_evidence_request,
    parse_fact_correction,
    parse_pdf_download_request,
    parse_report_request,
    parse_report_review_request,
    parse_timeline_request,
)
from app.db.session import get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.models.domain import Incident


def _create_incident(client: TestClient) -> tuple[str, int]:
    res = client.post("/api/v1/incidents", json={})
    assert res.status_code == 201
    data = res.json()
    return data["id"], data["version"]


def test_draft_endpoint_auth_validation_revision_and_rate_limit(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id, version = _create_incident(owner)
        stranger.post("/api/v1/incidents", json={})

        url = f"/api/v1/incidents/{inc_id}/reports/draft"
        # Stranger gets 404
        assert stranger.post(url, json={}).status_code == 404
        # Unauthenticated gets 404
        with TestClient(app) as anon:
            assert anon.post(url, json={}).status_code == 404

        # Extra field forbidden -> 422
        assert owner.post(url, json={"extraField": True}).status_code == 422
        assert owner.post(url, json={"language": "fr"}).status_code == 422

        # Mismatched expectedRevision -> 409
        assert owner.post(url, json={"expectedRevision": version + 1}).status_code == 409

        # Populate incident with a message
        msg_res = owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 5000 via UPI on PhonePe."},
        )
        assert msg_res.status_code == 200
        latest_version = msg_res.json()["incidentPatch"]["version"]

        # Valid request with no body
        draft_res = owner.post(url)
        assert draft_res.status_code == 200
        draft = draft_res.json()
        assert draft["metadata"]["incidentId"] == inc_id
        assert draft["metadata"]["sourceRevision"] == latest_version
        assert draft["metadata"]["generationMethod"] == "deterministic"
        assert draft["metadata"]["status"] == "draft"
        assert draft["reviewRequired"] is True
        assert draft["stale"] is False

        # Explicit Tamil language + expectedRevision
        ta_res = owner.post(url, json={"language": "ta", "expectedRevision": latest_version})
        assert ta_res.status_code == 200
        assert ta_res.json()["metadata"]["language"] == "ta"

        # Rate limit (20/min per session)
        statuses = [owner.post(url, json={}).status_code for _ in range(19)]
        assert 429 in statuses


def test_draft_endpoint_releases_lock_and_marks_stale_on_concurrent_update(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as client:
        inc_id, _ = _create_incident(client)
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Phishing link stole my bank login."},
        )

        class ConcurrentStub:
            settings = SimpleNamespace(llm_enabled=True, llm_timeout=5, llm_max_tokens=300)

            def __init__(self):
                self.slots = BoundedSemaphore(1)

            def infer(self, system, data, schema, deadline, tokens):
                # Simulate another writer updating the incident while LLM inference runs.
                # If the endpoint held a FOR UPDATE lock, this would deadlock/fail.
                with Session(get_engine()) as other_db, other_db.begin():
                    inc = other_db.get(Incident, UUID(inc_id))
                    inc.version += 1
                return {
                    "title": "Preliminary Cybercrime Incident Report",
                    "executiveSummary": "A phishing incident was reported by the user for personal review.",
                    "detailedNarrative": "The reporter described receiving a phishing link targeting bank login details.",
                    "uncertaintyNotes": ["Classification is provisional and requires confirmation."],
                    "recommendationWording": ["Preserve all available evidence before filing."],
                }

        app.state.generator = ConcurrentStub()
        res = client.post(f"/api/v1/incidents/{inc_id}/reports/draft", json={})
        assert res.status_code == 200
        draft = res.json()
        assert draft["metadata"]["generationMethod"] == "ollama"
        assert draft["stale"] is True


@pytest.mark.parametrize(
    "text,expected_lang,expected_missing",
    [
        ("Generate my cybercrime report", None, False),
        ("Prepare a complaint report", None, False),
        ("Prepare my report in Tamil", "ta", False),
        ("En incident-ku report ready pannu", None, False),
        ("Naan sonna details vechi complaint prepare pannunga", None, False),
        ("எனது புகார் அறிக்கையைத் தயாரிக்கவும்", None, False),
        ("Generate my report and tell me what information is still missing", None, True),
    ],
)
def test_parse_report_request_matches(text, expected_lang, expected_missing):
    req = parse_report_request(text)
    assert req is not None
    assert req.language == expected_lang
    assert req.wants_missing is expected_missing


@pytest.mark.parametrize(
    "text",
    [
        "how do I report?",
        "How do I register a cybercrime complaint step by step?",
        "I need to lodge a complaint",
        "Where should I report this?",
        "What documents should I prepare before filing a cybercrime complaint?",
        "Did you already submit my report?",
        "புகார் எப்படி",
        "pugaar epdi",
    ],
)
def test_parse_report_request_ignores_general_questions(text):
    assert parse_report_request(text) is None


def test_natural_language_report_trigger_preserves_state_and_language(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as client:
        inc_id, _ = _create_incident(client)
        r1 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 10000 via UPI."},
        )
        assert r1.status_code == 200
        state_before = r1.json()["conversationState"]
        next_field_before = r1.json()["nextField"]

        # Ask for report in Tamil — should NOT permanently change ctx.preferred_language
        r2 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m2", "content": "Prepare my report in Tamil"},
        )
        assert r2.status_code == 200
        body2 = r2.json()
        assert body2["conversationState"] == state_before
        assert body2["nextField"] == next_field_before
        assert body2["reportDraft"]["metadata"]["language"] == "ta"
        assert "deterministic" in body2["messages"][0]["content"]

        with Session(get_engine()) as db:
            inc = db.get(Incident, UUID(inc_id))
            assert inc.conversation_context.get("preferred_language") is None

        # Ask for report + missing info
        r3 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m3", "content": "Generate my report and tell me what information is still missing"},
        )
        assert r3.status_code == 200
        content3 = r3.json()["messages"][0]["content"]
        assert "Missing information:" in content3
        assert "Review reminder:" in content3


def test_timeline_endpoint_auth_tz_and_readonly(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id, version = _create_incident(owner)
        stranger.post("/api/v1/incidents", json={})

        url = f"/api/v1/incidents/{inc_id}/timeline"
        assert stranger.get(url).status_code == 404
        with TestClient(app) as anon:
            assert anon.get(url).status_code == 404

        assert owner.get(f"{url}?tz=Invalid/Zone").status_code == 422

        owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "m1",
                "content": "On 2026-12-05 at 10:30 AM I clicked a phishing link. On 2026-12-06 I contacted my bank.",
            },
        )
        res = owner.get(f"{url}?tz=Asia/Kolkata")
        assert res.status_code == 200
        tl = res.json()
        assert tl["incidentId"] == inc_id
        assert len(tl["events"]) >= 2
        assert tl["events"][0]["occurredDate"] == "2026-12-05"
        assert tl["events"][1]["occurredDate"] == "2026-12-06"
        # Read-only: version did not change
        assert owner.get(f"/api/v1/incidents/{inc_id}").json()["version"] == tl["sourceRevision"]


@pytest.mark.parametrize(
    "text,expected_kind",
    [
        ("Show my incident timeline", "full"),
        ("When did everything happen?", "full"),
        ("Arrange my incident details in order", "full"),
        ("What happened first?", "first"),
        ("What happened after the payment?", "after"),
        ("When did I contact my bank?", "when_event"),
        ("What dates are still missing?", "missing_dates"),
        ("Naan sonna events-a order-la sollu", "full"),
        ("En incident timeline ready pannu", "full"),
        ("நடந்த சம்பவங்களை காலவரிசைப்படி காட்டுங்கள்", "full"),
    ],
)
def test_parse_timeline_request_matches(text, expected_kind):
    req = parse_timeline_request(text)
    assert req is not None
    assert req.kind == expected_kind


def test_natural_language_timeline_triggers_preserve_state(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as client:
        inc_id, _ = _create_incident(client)
        r1 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "m1",
                "content": "On 2026-12-05 I paid INR 5000 on PhonePe. On 2026-12-06 I contacted my bank.",
            },
        )
        state_before = r1.json()["conversationState"]
        next_field_before = r1.json()["nextField"]

        r2 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m2", "content": "Show my incident timeline"},
        )
        assert r2.status_code == 200
        body2 = r2.json()
        assert body2["conversationState"] == state_before
        assert body2["nextField"] == next_field_before
        assert "timeline" in body2
        assert "2026-12-05" in body2["messages"][0]["content"]

        r3 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m3", "content": "What happened after the payment?"},
        )
        assert r3.status_code == 200
        assert "2026-12-06" in r3.json()["messages"][0]["content"]

        r4 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m4", "content": "Generate my report with the timeline"},
        )
        assert r4.status_code == 200
        body4 = r4.json()
        assert body4["reportDraft"]["timeline"] is not None
        assert "Timeline:" in body4["messages"][0]["content"]


def test_evidence_summary_endpoint_auth_lang_and_readonly(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id, _ = _create_incident(owner)
        stranger.post("/api/v1/incidents", json={})

        url = f"/api/v1/incidents/{inc_id}/evidence-summary"
        assert stranger.get(url).status_code == 404
        with TestClient(app) as anon:
            assert anon.get(url).status_code == 404

        assert owner.get(f"{url}?lang=fr").status_code == 422

        res = owner.get(f"{url}?lang=ta")
        assert res.status_code == 200
        data = res.json()
        assert data["incidentId"] == inc_id
        assert data["language"] == "ta"
        assert data["inventory"] == []
        assert owner.get(f"/api/v1/incidents/{inc_id}").json()["version"] == data["sourceRevision"]


@pytest.mark.parametrize(
    "text,expected_kind",
    [
        ("Show me the evidence I have uploaded", "summary"),
        ("What evidence have I provided?", "summary"),
        ("Summarize my transaction receipt", "summary"),
        ("Which evidence supports the reported transaction?", "support"),
        ("Have I confirmed the information in my screenshot?", "confirm_status"),
        ("What evidence is still missing?", "missing"),
        ("Does my receipt match the incident date?", "conflicts"),
        ("Why are these amounts different?", "conflicts"),
        ("Show the evidence references in my report", "references"),
        ("Naan upload panna evidence ellathayum summarize pannu", "summary"),
        ("En screenshot-la enna details confirm panniruken?", "confirm_status"),
        ("என்னிடம் உள்ள ஆதாரங்களைச் சுருக்கமாகக் கூறுங்கள்", "summary"),
    ],
)
def test_parse_evidence_request_matches(text, expected_kind):
    req = parse_evidence_request(text)
    assert req is not None
    assert req.kind == expected_kind


@pytest.mark.parametrize(
    "text",
    [
        "What evidence have I confirmed?",
        "Show me my confirmed evidence",
        "Please list the evidence for my complaint",
        "What evidence do I need?",
    ],
)
def test_parse_evidence_request_preserves_recall_and_guidance(text):
    assert parse_evidence_request(text) is None


def test_natural_language_evidence_triggers_preserve_state(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as client:
        inc_id, _ = _create_incident(client)
        r1 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 5000 via UPI."},
        )
        state_before = r1.json()["conversationState"]
        next_field_before = r1.json()["nextField"]

        r2 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m2", "content": "Show me the evidence I have uploaded"},
        )
        assert r2.status_code == 200
        body2 = r2.json()
        assert body2["conversationState"] == state_before
        assert body2["nextField"] == next_field_before
        assert body2["evidenceSummary"]["incidentId"] == inc_id
        assert "Evidence Summary" in body2["messages"][0]["content"]


def test_report_review_edit_validate_regenerate_approve_lifecycle(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id, _ = _create_incident(owner)
        stranger.post("/api/v1/incidents", json={})

        m1 = owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 5000 via UPI on PhonePe."},
        )
        assert m1.status_code == 200
        inc_rev = m1.json()["incidentPatch"]["version"]

        # Create/get review
        r_create = owner.post(f"/api/v1/incidents/{inc_id}/reports/review", json={})
        assert r_create.status_code == 200
        review = r_create.json()
        report_id = review["reportId"]
        assert review["reportRevision"] == 1
        assert review["lifecycleState"] in {"draft", "review_required"}
        assert r_create.headers.get("cache-control") == "no-store"

        # Cross-session 404
        assert stranger.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 404
        assert stranger.post(f"/api/v1/incidents/{inc_id}/reports/{report_id}/validate").status_code == 404

        # Read-only GET
        r_get = owner.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}")
        assert r_get.status_code == 200
        assert r_get.json()["reportId"] == report_id

        # Protected field rejected (422)
        assert owner.patch(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}",
            json={
                "expectedReportRevision": 1,
                "expectedIncidentRevision": inc_rev,
                "facts": {"owner_id": "bad"},
            },
        ).status_code == 422

        # Mismatched revision -> 409
        assert owner.patch(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}",
            json={
                "expectedReportRevision": 99,
                "expectedIncidentRevision": inc_rev,
                "narrative": {"title": "Updated Cybercrime Draft Title"},
            },
        ).status_code == 409

        # Valid narrative edit
        r_patch = owner.patch(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}",
            json={
                "expectedReportRevision": 1,
                "expectedIncidentRevision": inc_rev,
                "narrative": {"title": "Updated Cybercrime Draft Title"},
            },
        )
        assert r_patch.status_code == 200
        patched = r_patch.json()
        assert patched["reportRevision"] == 2
        assert "title" in patched["manualEdits"]

        # Validate
        r_val = owner.post(f"/api/v1/incidents/{inc_id}/reports/{report_id}/validate")
        assert r_val.status_code == 200
        assert "valid" in r_val.json()

        # Regenerate without overwriteManualEdits -> 409
        assert owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/regenerate",
            json={"expectedReportRevision": 2, "sections": ["all"], "overwriteManualEdits": False},
        ).status_code == 409

        # Regenerate with overwriteManualEdits=True -> 200
        r_regen = owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/regenerate",
            json={"expectedReportRevision": 2, "sections": ["all"], "overwriteManualEdits": True},
        )
        assert r_regen.status_code == 200
        regen = r_regen.json()
        assert regen["reportRevision"] == 3

        # Approve without acknowledgeReview -> 422
        assert owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/approve",
            json={
                "expectedReportRevision": 3,
                "expectedIncidentRevision": regen["sourceIncidentRevision"],
                "acknowledgeReview": False,
            },
        ).status_code == 422

        # Approve -> 200
        r_app = owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/approve",
            json={
                "expectedReportRevision": 3,
                "expectedIncidentRevision": regen["sourceIncidentRevision"],
                "acknowledgeReview": True,
                "acknowledgeConflicts": True,
            },
        )
        assert r_app.status_code == 200
        approved = r_app.json()
        assert approved["lifecycleState"] == "approved"
        assert approved["approvedSnapshot"] is not None


@pytest.mark.parametrize(
    "text,expected_kind",
    [
        ("Show my report", "show"),
        ("I want to correct my report", "edit"),
        ("Regenerate my report", "regenerate"),
        ("Is my report ready for approval?", "approval_readiness"),
        ("En report-a edit pannanum", "edit"),
        ("எனது அறிக்கையைத் திருத்த வேண்டும்", "edit"),
    ],
)
def test_parse_report_review_request_matches(text, expected_kind):
    req = parse_report_review_request(text)
    assert req is not None
    assert req.kind == expected_kind


def test_nl_review_and_factual_correction_never_auto_approve(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as client:
        inc_id, _ = _create_incident(client)
        r1 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 5000 via UPI."},
        )
        next_field_before = r1.json()["nextField"]

        # Factual correction in Tanglish
        assert parse_fact_correction("Amount 5000 illa, 4200") == {"financialLoss": {"amount": 4200.0, "currency": "INR"}}
        r2 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m2", "content": "Amount 5000 illa, 4200"},
        )
        assert r2.status_code == 200
        assert r2.json()["incidentPatch"]["financialLoss"]["value"]["amount"] == 4200
        assert r2.json()["nextField"] == next_field_before

        # Show my report & check approval readiness -> never auto-approved
        r3 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m3", "content": "Is my report ready for approval?"},
        )
        assert r3.status_code == 200
        rev = r3.json()["reportReview"]
        assert rev["lifecycleState"] != "approved"
        assert rev["approvedSnapshot"] is None
        assert "cannot be completed from chat" in r3.json()["messages"][0]["content"]

        # Saying "okay" never auto-approves
        r4 = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m4", "content": "okay"},
        )
        assert r4.status_code == 200
        r_check = client.get(f"/api/v1/incidents/{inc_id}/reports/{rev['reportId']}")
        assert r_check.json()["lifecycleState"] != "approved"


def test_pdf_export_endpoint_and_nl_triggers(app):
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))

    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id, _ = _create_incident(owner)
        stranger.post("/api/v1/incidents", json={})

        owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m1", "content": "Someone scammed me of INR 4200 via UPI on PhonePe."},
        )
        rev = owner.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json()
        report_id = rev["reportId"]
        pdf_url = f"/api/v1/incidents/{inc_id}/reports/{report_id}/pdf"

        # Unapproved -> 409
        assert owner.get(pdf_url).status_code == 409
        # Cross-session -> 404
        assert stranger.get(pdf_url).status_code == 404

        # NL download before approval guides to approve first
        nl_before = owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m2", "content": "Download my report"},
        )
        assert nl_before.status_code == 200
        assert "approved" in nl_before.json()["messages"][0]["content"].lower()
        assert nl_before.json()["reportReview"]["lifecycleState"] != "approved"

        # Approve
        app_res = owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/approve",
            json={
                "expectedReportRevision": rev["reportRevision"],
                "expectedIncidentRevision": rev["sourceIncidentRevision"],
                "acknowledgeReview": True,
                "acknowledgeConflicts": True,
            },
        )
        assert app_res.status_code == 200

        # Export PDF -> 200 application/pdf
        pdf_res = owner.get(pdf_url)
        assert pdf_res.status_code == 200
        assert pdf_res.headers["content-type"] == "application/pdf"
        assert pdf_res.headers["cache-control"] == "private, no-store"
        assert pdf_res.headers["x-content-type-options"] == "nosniff"
        assert "attachment; filename=\"ARAN_AI_Incident_Report_" in pdf_res.headers["content-disposition"]
        assert pdf_res.content.startswith(b"%PDF-")

        # NL download after approval attaches reportReview and guides to button
        nl_after = owner.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m3", "content": "Export my complaint as PDF"},
        )
        assert nl_after.status_code == 200
        assert nl_after.json()["reportReview"]["lifecycleState"] == "approved"
        assert "Download PDF" in nl_after.json()["messages"][0]["content"]

        # Stale after incident edit -> 409 on PDF export
        owner.patch(f"/api/v1/incidents/{inc_id}", json={"platform": "Google Pay"})
        assert owner.get(pdf_url).status_code == 409


@pytest.mark.parametrize(
    "text",
    [
        "Download my report",
        "Export my complaint as PDF",
        "Give me the PDF version",
        "Can I download my incident report?",
        "En report-a PDF-ah kudu",
        "எனது அறிக்கையை PDF வடிவில் பதிவிறக்க வேண்டும்",
    ],
)
def test_parse_pdf_download_request_matches(text):
    assert parse_pdf_download_request(text) is not None


@pytest.mark.parametrize(
    "text",
    [
        "What is a PDF?",
        "How do I download my receipt from the cybercrime portal?",
        "Did you already submit my report?",
    ],
)
def test_parse_pdf_download_request_ignores_general_questions(text):
    assert parse_pdf_download_request(text) is None




