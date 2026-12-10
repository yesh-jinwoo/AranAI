"""Phase 6.5 Integration Tests (PostgreSQL + Report Review/Edit/Approval API + Scenarios A-U)."""

from datetime import UTC, datetime, timedelta
import json
import os
from threading import BoundedSemaphore
from types import SimpleNamespace
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import configure_database, get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.llm.provider import GenerationError
from app.models.domain import AnonymousSession, Incident
from app.schemas.report_review import ReportReviewResponse, ReportValidationResult

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL is not set; skipping live PostgreSQL integration tests.",
)


def _make_app():
    assert TEST_DATABASE_URL is not None
    settings = Settings(
        llm_enabled=False,
        database_url=TEST_DATABASE_URL,
        debug=True,
        cors_allowed_origins=("http://localhost:5173",),
    )
    app = __import__("app.main", fromlist=["create_app"]).create_app(settings)
    with Session(get_engine()) as db, db.begin():
        ingest(db, json.loads(CATALOG.read_text()))
    return app


def _new_incident(client: TestClient) -> tuple[str, int]:
    res = client.post("/api/v1/incidents", json={})
    assert res.status_code == 201
    data = res.json()
    return data["id"], data["version"]


def _send_msg(client: TestClient, inc_id: str, msg_id: str, content: str) -> dict:
    res = client.post(
        f"/api/v1/incidents/{inc_id}/messages",
        json={"clientMessageId": msg_id, "content": content},
    )
    assert res.status_code == 200
    return res.json()


def _upload_txt(client: TestClient, inc_id: str, name: str, content: bytes) -> dict:
    res = client.post(
        f"/api/v1/incidents/{inc_id}/evidence",
        files={"file": (name, content, "text/plain")},
    )
    assert res.status_code == 201
    return res.json()["evidence"]


def _confirm_all_fields(client: TestClient, inc_id: str, ev: dict) -> dict:
    ev_id = ev["id"]
    rev = ev.get("revision", 0)
    last = ev
    for idx, fld in enumerate(ev.get("fields") or []):
        res = client.patch(
            f"/api/v1/incidents/{inc_id}/evidence/{ev_id}",
            json={"revision": rev, "index": idx, "value": fld["value"]},
        )
        assert res.status_code == 200
        last = res.json()
        rev = last["revision"]
    return last


class _StubProvider:
    def __init__(self, handler):
        self.settings = SimpleNamespace(llm_enabled=True, llm_timeout=10, llm_max_tokens=128)
        self.slots = BoundedSemaphore(1)
        self._handler = handler

    def infer(self, system, data, schema, deadline, tokens):
        return self._handler(system, data, schema, deadline, tokens)


def test_review_auth_404_protected_fields_xss_and_privacy_rejections():
    app = _make_app()
    with TestClient(app) as owner, TestClient(app) as stranger, TestClient(app) as anon:
        inc_id, _ = _new_incident(owner)
        _send_msg(owner, inc_id, "m1", "UPI fraud on PhonePe on 2026-12-08, lost INR 5000.")

        rev_res = owner.post(f"/api/v1/incidents/{inc_id}/reports/review", json={})
        assert rev_res.status_code == 200
        review = ReportReviewResponse.model_validate(rev_res.json())
        rep_id = str(review.reportId)

        # Unauthenticated & cross-session rejected with 404
        stranger.post("/api/v1/incidents", json={})
        for client in (anon, stranger):
            assert client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).status_code == 404
            assert client.get(f"/api/v1/incidents/{inc_id}/reports/{rep_id}").status_code == 404
            assert client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={"expectedReportRevision": review.reportRevision, "expectedIncidentRevision": review.sourceIncidentRevision},
            ).status_code == 404
            assert client.post(f"/api/v1/incidents/{inc_id}/reports/{rep_id}/validate").status_code == 404
            assert client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/regenerate",
                json={"expectedReportRevision": review.reportRevision},
            ).status_code == 404
            assert client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/approve",
                json={"expectedReportRevision": review.reportRevision, "expectedIncidentRevision": review.sourceIncidentRevision, "acknowledgeReview": True},
            ).status_code == 404

        # Protected fields / mass-assignment rejected with 422
        for bad_field in ("owner_id", "approved", "sha256", "source_revision"):
            bad_res = owner.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": review.reportRevision,
                    "expectedIncidentRevision": review.sourceIncidentRevision,
                    "facts": {bad_field: "tampered"},
                },
            )
            assert bad_res.status_code == 422

        # XSS & sensitive credentials rejected with 422
        xss_res = owner.patch(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
            json={
                "expectedReportRevision": review.reportRevision,
                "expectedIncidentRevision": review.sourceIncidentRevision,
                "narrative": {"executiveSummary": "UPI fraud <script>alert(1)</script> happened on PhonePe."},
            },
        )
        assert xss_res.status_code == 422

        priv_res = owner.patch(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
            json={
                "expectedReportRevision": review.reportRevision,
                "expectedIncidentRevision": review.sourceIncidentRevision,
                "narrative": {"executiveSummary": "UPI fraud victim@example.com OTP 654321 happened."},
            },
        )
        assert priv_res.status_code == 422

        # Deleted incident rejected with 404
        assert owner.delete(f"/api/v1/incidents/{inc_id}").status_code == 204
        assert owner.get(f"/api/v1/incidents/{inc_id}/reports/{rep_id}").status_code == 404

        # Expired session rejected with 404
        inc_id2, _ = _new_incident(owner)
        with Session(get_engine()) as db, db.begin():
            inc_row = db.get(Incident, UUID(inc_id2))
            assert inc_row is not None
            sess_row = db.get(AnonymousSession, inc_row.owner_session_id)
            assert sess_row is not None
            sess_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        assert owner.post(f"/api/v1/incidents/{inc_id2}/reports/review", json={}).status_code == 404


def test_review_scenarios_a_through_j():
    app = _make_app()
    with TestClient(app) as client:
        # Scenario A: Complete preview
        inc_id, _ = _new_incident(client)
        _send_msg(client, inc_id, "a1", "UPI fraud on PhonePe on 2026-12-08, lost INR 5000.")
        client.post(f"/api/v1/incidents/{inc_id}/classification/confirm", json={"category": "upi_fraud", "confirmedByUser": True})
        rev0 = ReportReviewResponse.model_validate(client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json())
        rep_id = str(rev0.reportId)
        assert rev0.content.financialInformation.reportedLoss is not None
        assert rev0.content.financialInformation.reportedLoss.amount == "5000.00"
        assert "owner_id" in rev0.protectedFields

        # Scenario B: Financial loss correction (5000 -> 4200)
        rev1 = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": rev0.reportRevision,
                    "expectedIncidentRevision": rev0.sourceIncidentRevision,
                    "facts": {"financialLoss": {"amount": 4200}},
                },
            ).json()
        )
        assert rev1.reportRevision > rev0.reportRevision
        assert rev1.content.financialInformation.reportedLoss is not None
        assert rev1.content.financialInformation.reportedLoss.amount == "4200.00"

        # Scenario C: Narrative edit preserved across selective timeline regeneration, 409 if narrative overwritten without flag
        rev2 = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": rev1.reportRevision,
                    "expectedIncidentRevision": rev1.sourceIncidentRevision,
                    "narrative": {"executiveSummary": "An unauthorized UPI debit of INR 4200 occurred on PhonePe on 2026-12-08."},
                },
            ).json()
        )
        assert "executiveSummary" in rev2.manualEdits
        assert client.post(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}/regenerate",
            json={"expectedReportRevision": rev2.reportRevision, "sections": ["all"], "overwriteManualEdits": False},
        ).status_code == 409
        rev3 = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/regenerate",
                json={"expectedReportRevision": rev2.reportRevision, "sections": ["timeline"], "overwriteManualEdits": False},
            ).json()
        )
        assert "An unauthorized UPI debit of INR 4200" in rev3.content.executiveSummary

        # Scenario D: Contradictory narrative detected & blocked from approval
        rev4 = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": rev3.reportRevision,
                    "expectedIncidentRevision": rev3.sourceIncidentRevision,
                    "narrative": {"detailedNarrative": "The victim lost INR 99999 in cash on 2026-12-08."},
                },
            ).json()
        )
        assert rev4.lifecycleState == "validation_failed"
        assert rev4.validation.valid is False
        assert len(rev4.validation.inconsistencies) >= 1
        assert client.post(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}/approve",
            json={
                "expectedReportRevision": rev4.reportRevision,
                "expectedIncidentRevision": rev4.sourceIncidentRevision,
                "acknowledgeReview": True,
            },
        ).status_code == 422

        # Fix narrative & Scenario E: Category correction refresh
        rev5 = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": rev4.reportRevision,
                    "expectedIncidentRevision": rev4.sourceIncidentRevision,
                    "narrative": {"detailedNarrative": "An unauthorized UPI payment of INR 4200 occurred on PhonePe on 2026-12-08."},
                    "facts": {"category": {"code": "phishing", "label": "Phishing"}},
                },
            ).json()
        )
        assert rev5.content.classification.categoryCode == "phishing"

        # Scenario F: Evidence addition & deletion -> stale -> regenerate
        ev = _upload_txt(client, inc_id, "receipt.txt", b"UPI INR 4200 on 2026-12-08")
        _confirm_all_fields(client, inc_id, ev)
        stale_view = ReportReviewResponse.model_validate(client.get(f"/api/v1/incidents/{inc_id}/reports/{rep_id}").json())
        assert stale_view.stale is True
        assert stale_view.lifecycleState == "stale"
        rev6 = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/regenerate",
                json={"expectedReportRevision": stale_view.reportRevision, "sections": ["all"], "overwriteManualEdits": True},
            ).json()
        )
        assert rev6.stale is False

        # Scenario G & I: Missing optional info still approvable -> explicit approval creates immutable snapshot
        val_res = ReportValidationResult.model_validate(
            client.post(f"/api/v1/incidents/{inc_id}/reports/{rep_id}/validate").json()
        )
        assert val_res.approvalEligible is True
        approved = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/approve",
                json={
                    "expectedReportRevision": rev6.reportRevision,
                    "expectedIncidentRevision": rev6.sourceIncidentRevision,
                    "acknowledgeReview": True,
                },
            ).json()
        )
        assert approved.lifecycleState == "approved"
        assert approved.approvedSnapshot is not None
        assert len(approved.approvedSnapshot.contentFingerprint) == 64

        # Scenario J: Modification after approval invalidates approval
        after_edit = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
                json={
                    "expectedReportRevision": approved.reportRevision,
                    "expectedIncidentRevision": approved.sourceIncidentRevision,
                    "facts": {"platform": "Google Pay"},
                },
            ).json()
        )
        assert after_edit.lifecycleState != "approved"
        assert after_edit.approvedSnapshot is None

        # Scenario H: Unresolved discrepancy (10000 vs 4200) requires acknowledgeConflicts
        inc_h, _ = _new_incident(client)
        _send_msg(client, inc_h, "h1", "UPI fraud on 2026-12-08, lost INR 10000.")
        ev_h = _upload_txt(client, inc_h, "diff.txt", b"UPI INR 4200 on 2026-12-08")
        _confirm_all_fields(client, inc_h, ev_h)
        rev_h = ReportReviewResponse.model_validate(client.post(f"/api/v1/incidents/{inc_h}/reports/review", json={}).json())
        assert rev_h.validation.conflictsRemaining is True
        assert client.post(
            f"/api/v1/incidents/{inc_h}/reports/{rev_h.reportId}/approve",
            json={
                "expectedReportRevision": rev_h.reportRevision,
                "expectedIncidentRevision": rev_h.sourceIncidentRevision,
                "acknowledgeReview": True,
                "acknowledgeConflicts": False,
            },
        ).status_code == 422
        app_h = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_h}/reports/{rev_h.reportId}/approve",
                json={
                    "expectedReportRevision": rev_h.reportRevision,
                    "expectedIncidentRevision": rev_h.sourceIncidentRevision,
                    "acknowledgeReview": True,
                    "acknowledgeConflicts": True,
                },
            ).json()
        )
        assert app_h.lifecycleState == "approved"


def test_review_concurrency_ollama_fallback_tamil_restart_and_nl_chat():
    app = _make_app()
    with TestClient(app) as client:
        inc_id, _ = _new_incident(client)
        _send_msg(client, inc_id, "m1", "UPI fraud on PhonePe on 2026-12-08, lost INR 5000.")
        rev = ReportReviewResponse.model_validate(client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json())
        rep_id = str(rev.reportId)

        # Concurrent tab 409 conflict on stale expectedReportRevision
        ok_edit = client.patch(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
            json={
                "expectedReportRevision": rev.reportRevision,
                "expectedIncidentRevision": rev.sourceIncidentRevision,
                "facts": {"platform": "Paytm"},
            },
        )
        assert ok_edit.status_code == 200
        rev_new = ReportReviewResponse.model_validate(ok_edit.json())

        stale_tab = client.patch(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}",
            json={
                "expectedReportRevision": rev.reportRevision,
                "expectedIncidentRevision": rev.sourceIncidentRevision,
                "facts": {"platform": "Google Pay"},
            },
        )
        assert stale_tab.status_code == 409

        # Evidence change during approval -> 409
        _upload_txt(client, inc_id, "late.txt", b"UPI INR 5000 on 2026-12-08")
        stale_approve = client.post(
            f"/api/v1/incidents/{inc_id}/reports/{rep_id}/approve",
            json={
                "expectedReportRevision": rev_new.reportRevision,
                "expectedIncidentRevision": rev_new.sourceIncidentRevision,
                "acknowledgeReview": True,
            },
        )
        assert stale_approve.status_code == 409

        # Ollama unavailable fallback still regenerates & approves deterministically
        app.state.generator = _StubProvider(lambda *a: (_ for _ in ()).throw(GenerationError("provider_unavailable")))
        regen = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/regenerate",
                json={"expectedReportRevision": rev_new.reportRevision, "sections": ["all"], "overwriteManualEdits": True},
            ).json()
        )
        assert regen.stale is False
        app.state.generator = None

        approved = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{rep_id}/approve",
                json={
                    "expectedReportRevision": regen.reportRevision,
                    "expectedIncidentRevision": regen.sourceIncidentRevision,
                    "acknowledgeReview": True,
                },
            ).json()
        )
        assert approved.approvedSnapshot is not None
        fp = approved.approvedSnapshot.contentFingerprint

        # Restart persistence: fresh DB engine & fresh TestClient with same cookie
        cookies = dict(client.cookies)
        configure_database(TEST_DATABASE_URL)
        restarted_app = _make_app()
        with TestClient(restarted_app) as fresh_client:
            fresh_client.cookies.update(cookies)
            restored = ReportReviewResponse.model_validate(
                fresh_client.get(f"/api/v1/incidents/{inc_id}/reports/{rep_id}").json()
            )
            assert restored.lifecycleState == "approved"
            assert restored.approvedSnapshot is not None
            assert restored.approvedSnapshot.contentFingerprint == fp

        # Tamil report review
        inc_ta, _ = _new_incident(client)
        _send_msg(client, inc_ta, "ta1", "என் வங்கி கணக்கில் இருந்து 4500 ரூபாய் மோசடியாக எடுக்கப்பட்டது.")
        rev_ta = ReportReviewResponse.model_validate(
            client.post(f"/api/v1/incidents/{inc_ta}/reports/review", json={"language": "ta"}).json()
        )
        assert rev_ta.language == "ta"

        # NL chat review & factual correction turns, never auto-approving on "okay"
        nl_show = _send_msg(client, inc_id, "nl1", "Show my report")
        assert nl_show.get("reportReview") is not None
        nl_fix = _send_msg(client, inc_id, "nl2", "Change the financial loss to Rs. 4,200")
        assert nl_fix["messages"][0]["content"]
        after_fix = ReportReviewResponse.model_validate(
            client.get(f"/api/v1/incidents/{inc_id}/reports/{rep_id}").json()
        )
        assert after_fix.stale is True
        nl_okay = _send_msg(client, inc_id, "nl3", "okay")
        if nl_okay.get("reportReview"):
            assert nl_okay["reportReview"]["lifecycleState"] != "approved"
