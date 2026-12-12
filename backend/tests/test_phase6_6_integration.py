"""Phase 6.6 Integration Tests (PostgreSQL + PDF Export API + Scenarios A-N)."""

from datetime import UTC, datetime, timedelta
import asyncio
import copy
import io
import json
import os
from threading import BoundedSemaphore
from types import SimpleNamespace
from uuid import UUID

from fastapi.testclient import TestClient
import httpx
from pypdf import PdfReader
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import get_engine
from app.knowledge.ingest import CATALOG, ingest
from app.llm.provider import GenerationError
from app.models.domain import AnonymousSession, Incident, ReportGeneration
from app.schemas.report_review import ReportReviewResponse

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


def _create_and_approve_review(
    client: TestClient,
    inc_id: str,
    *,
    language: str | None = None,
    acknowledge_conflicts: bool = False,
) -> ReportReviewResponse:
    body = {"language": language} if language else {}
    rev = ReportReviewResponse.model_validate(
        client.post(f"/api/v1/incidents/{inc_id}/reports/review", json=body).json()
    )
    app_res = client.post(
        f"/api/v1/incidents/{inc_id}/reports/{rev.reportId}/approve",
        json={
            "expectedReportRevision": rev.reportRevision,
            "expectedIncidentRevision": rev.sourceIncidentRevision,
            "acknowledgeReview": True,
            "acknowledgeConflicts": acknowledge_conflicts,
        },
    )
    assert app_res.status_code == 200
    return ReportReviewResponse.model_validate(app_res.json())


def _extract_pdf_text(pdf_bytes: bytes) -> tuple[PdfReader, str]:
    assert pdf_bytes.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    return reader, text


class _StubProvider:
    def __init__(self, handler):
        self.settings = SimpleNamespace(llm_enabled=True, llm_timeout=10, llm_max_tokens=128)
        self.slots = BoundedSemaphore(1)
        self._handler = handler

    def infer(self, system, data, schema, deadline, tokens):
        return self._handler(system, data, schema, deadline, tokens)


def test_pdf_auth_headers_read_only_404_409_and_422_secret_rejection():
    app = _make_app()
    with TestClient(app) as owner, TestClient(app) as stranger, TestClient(app) as anon:
        inc_id, _ = _new_incident(owner)
        _send_msg(owner, inc_id, "m1", "UPI fraud on PhonePe on 2026-12-08, lost INR 4200.")

        # Unapproved draft -> 409
        rev0 = ReportReviewResponse.model_validate(
            owner.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json()
        )
        rep_id = str(rev0.reportId)
        pdf_url = f"/api/v1/incidents/{inc_id}/reports/{rep_id}/pdf"
        assert owner.get(pdf_url).status_code == 409

        # Approve -> 200 with exact headers, valid PDF, zero DB mutations
        approved = _create_and_approve_review(owner, inc_id)
        assert approved.lifecycleState == "approved"
        before = owner.get(f"/api/v1/incidents/{inc_id}").json()
        res = owner.get(pdf_url)
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"
        assert res.headers["content-disposition"].startswith('attachment; filename="ARAN_AI_Incident_Report_')
        assert res.headers["cache-control"] == "private, no-store"
        assert res.headers["x-content-type-options"] == "nosniff"
        _extract_pdf_text(res.content)
        after = owner.get(f"/api/v1/incidents/{inc_id}").json()
        assert after["version"] == before["version"]
        assert after["updatedAt"] == before["updatedAt"]

        # Unauthenticated & cross-session -> 404
        stranger.post("/api/v1/incidents", json={})
        assert anon.get(pdf_url).status_code == 404
        assert stranger.get(pdf_url).status_code == 404

        # Stale approval after incident edit -> 409
        assert owner.patch(f"/api/v1/incidents/{inc_id}", json={"platform": "Google Pay"}).status_code == 200
        assert owner.get(pdf_url).status_code == 409

        # 422 if prohibited secret exists in approved snapshot
        inc_sec, _ = _new_incident(owner)
        _send_msg(owner, inc_sec, "s1", "UPI fraud on PhonePe on 2026-12-08, lost INR 2000.")
        sec_app = _create_and_approve_review(owner, inc_sec)
        with Session(get_engine()) as db, db.begin():
            row = db.scalar(
                select(ReportGeneration).where(
                    ReportGeneration.id == sec_app.reportId,
                    ReportGeneration.incident_id == UUID(inc_sec),
                )
            )
            assert row is not None
            snap = copy.deepcopy(row.report_snapshot)
            snap["approvedSnapshot"]["content"]["detailedNarrative"] = "Leaked OTP 654321 and password=secret123."
            row.report_snapshot = snap
        assert owner.get(f"/api/v1/incidents/{inc_sec}/reports/{sec_app.reportId}/pdf").status_code == 422

        # Deleted incident -> 404
        assert owner.delete(f"/api/v1/incidents/{inc_id}").status_code == 204
        assert owner.get(pdf_url).status_code == 404

        # Expired session -> 404
        inc_exp, _ = _new_incident(owner)
        _send_msg(owner, inc_exp, "e1", "UPI fraud on PhonePe on 2026-12-08, lost INR 1000.")
        exp_app = _create_and_approve_review(owner, inc_exp)
        with Session(get_engine()) as db, db.begin():
            inc_row = db.get(Incident, UUID(inc_exp))
            assert inc_row is not None
            sess_row = db.get(AnonymousSession, inc_row.owner_session_id)
            assert sess_row is not None
            sess_row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        assert owner.get(f"/api/v1/incidents/{inc_exp}/reports/{exp_app.reportId}/pdf").status_code == 404


def test_pdf_scenarios_a_through_h():
    app = _make_app()
    with TestClient(app) as client:
        # Scenario A & D: UPI financial fraud PDF with multiple evidence [EVID-001], [EVID-002]
        inc_a, _ = _new_incident(client)
        _send_msg(client, inc_a, "a1", "UPI fraud on PhonePe on 2026-12-08, lost INR 4200.")
        client.post(f"/api/v1/incidents/{inc_a}/classification/confirm", json={"category": "upi_fraud", "confirmedByUser": True})
        ev1 = _upload_txt(client, inc_a, "r1.txt", b"UPI INR 4200 on 2026-12-08 PhonePe")
        ev2 = _upload_txt(client, inc_a, "r2.txt", b"Bank alert INR 4200 on 2026-12-08")
        _confirm_all_fields(client, inc_a, ev1)
        _confirm_all_fields(client, inc_a, ev2)
        app_a = _create_and_approve_review(client, inc_a)
        pdf_a = client.get(f"/api/v1/incidents/{inc_a}/reports/{app_a.reportId}/pdf")
        assert pdf_a.status_code == 200
        _, text_a = _extract_pdf_text(pdf_a.content)
        assert "4200.00" in text_a
        assert "EVID-001" in text_a
        assert "EVID-002" in text_a

        # Scenario H: Evidence deletion -> stale 409 -> re-approve -> latest PDF
        assert client.delete(f"/api/v1/incidents/{inc_a}/evidence/{ev2['id']}").status_code == 204
        assert client.get(f"/api/v1/incidents/{inc_a}/reports/{app_a.reportId}/pdf").status_code == 409
        regen_a = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_a}/reports/{app_a.reportId}/regenerate",
                json={"expectedReportRevision": app_a.reportRevision, "sections": ["all"], "overwriteManualEdits": True},
            ).json()
        )
        re_app = client.post(
            f"/api/v1/incidents/{inc_a}/reports/{app_a.reportId}/approve",
            json={
                "expectedReportRevision": regen_a.reportRevision,
                "expectedIncidentRevision": regen_a.sourceIncidentRevision,
                "acknowledgeReview": True,
            },
        )
        assert re_app.status_code == 200
        pdf_a2 = client.get(f"/api/v1/incidents/{inc_a}/reports/{app_a.reportId}/pdf")
        assert pdf_a2.status_code == 200
        _, text_a2 = _extract_pdf_text(pdf_a2.content)
        assert "EVID-002" not in text_a2

        # Scenario B: Account compromise (no financial section)
        inc_b, _ = _new_incident(client)
        _send_msg(client, inc_b, "b1", "My Instagram account was hacked on 2026-12-07.")
        client.post(f"/api/v1/incidents/{inc_b}/classification/confirm", json={"category": "social_media_hacking", "confirmedByUser": True})
        app_b = _create_and_approve_review(client, inc_b)
        pdf_b = client.get(f"/api/v1/incidents/{inc_b}/reports/{app_b.reportId}/pdf")
        assert pdf_b.status_code == 200
        _, text_b = _extract_pdf_text(pdf_b.content)
        assert "Financial Information" not in text_b

        # Scenario C: Incomplete info (unknown date, no evidence)
        inc_c, _ = _new_incident(client)
        _send_msg(client, inc_c, "c1", "Someone harassed me online. I do not know the date.")
        app_c = _create_and_approve_review(client, inc_c)
        pdf_c = client.get(f"/api/v1/incidents/{inc_c}/reports/{app_c.reportId}/pdf")
        assert pdf_c.status_code == 200
        _extract_pdf_text(pdf_c.content)

        # Scenario E: Financial discrepancy (10000 vs 4200)
        inc_e, _ = _new_incident(client)
        _send_msg(client, inc_e, "e1", "UPI fraud on 2026-12-08, lost INR 10000.")
        ev_e = _upload_txt(client, inc_e, "diff.txt", b"UPI INR 4200 on 2026-12-08")
        _confirm_all_fields(client, inc_e, ev_e)
        app_e = _create_and_approve_review(client, inc_e, acknowledge_conflicts=True)
        pdf_e = client.get(f"/api/v1/incidents/{inc_e}/reports/{app_e.reportId}/pdf")
        assert pdf_e.status_code == 200
        _, text_e = _extract_pdf_text(pdf_e.content)
        assert "10000.00" in text_e
        assert "4200.00" in text_e

        # Scenario F: Multi-page report
        inc_f, _ = _new_incident(client)
        _send_msg(client, inc_f, "f1", "UPI fraud on PhonePe on 2026-12-08, lost INR 5000.")
        rev_f = ReportReviewResponse.model_validate(client.post(f"/api/v1/incidents/{inc_f}/reports/review", json={}).json())
        long_text = "\n".join([f"Paragraph {i}: Detailed incident observation on 2026-12-08 for INR 5000." for i in range(1, 70)])
        edited_f = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_f}/reports/{rev_f.reportId}",
                json={
                    "expectedReportRevision": rev_f.reportRevision,
                    "expectedIncidentRevision": rev_f.sourceIncidentRevision,
                    "narrative": {"detailedNarrative": long_text},
                },
            ).json()
        )
        app_f = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_f}/reports/{edited_f.reportId}/approve",
                json={
                    "expectedReportRevision": edited_f.reportRevision,
                    "expectedIncidentRevision": edited_f.sourceIncidentRevision,
                    "acknowledgeReview": True,
                },
            ).json()
        )
        pdf_f = client.get(f"/api/v1/incidents/{inc_f}/reports/{app_f.reportId}/pdf")
        assert pdf_f.status_code == 200
        reader_f, _ = _extract_pdf_text(pdf_f.content)
        assert len(reader_f.pages) >= 2

        # Scenario G: Tamil & mixed EN/TA PDF
        inc_g, _ = _new_incident(client)
        _send_msg(client, inc_g, "g1", "PhonePe வழியாக 2026-12-08 அன்று 4500 ரூபாய் மோசடியாக எடுக்கப்பட்டது.")
        assert client.patch(f"/api/v1/incidents/{inc_g}", json={"financialLoss": {"amount": 4500}}).status_code == 200
        app_g = _create_and_approve_review(client, inc_g, language="ta")
        pdf_g = client.get(f"/api/v1/incidents/{inc_g}/reports/{app_g.reportId}/pdf")
        assert pdf_g.status_code == 200
        _, text_g = _extract_pdf_text(pdf_g.content)
        assert "4500.00" in text_g
        assert "PhonePe" in text_g


def test_pdf_scenarios_i_through_n_xss_offline_concurrent_and_nl():
    app = _make_app()
    with TestClient(app) as client:
        # Scenario I/J: Special characters / markup escaped safely
        inc_id, _ = _new_incident(client)
        _send_msg(client, inc_id, "m1", "UPI fraud on PhonePe & PayTM on 2026-12-08, lost INR 3000.")
        rev = ReportReviewResponse.model_validate(client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json())
        edited = ReportReviewResponse.model_validate(
            client.patch(
                f"/api/v1/incidents/{inc_id}/reports/{rev.reportId}",
                json={
                    "expectedReportRevision": rev.reportRevision,
                    "expectedIncidentRevision": rev.sourceIncidentRevision,
                    "narrative": {"executiveSummary": "Incident involved <b>fake</b> & misleading PhonePe link for INR 3000."},
                },
            ).json()
        )

        # Scenario M/N (unapproved): NL "Download my report" must guide to approve, never bypass
        nl_unapproved = _send_msg(client, inc_id, "nl_dl_1", "Download my report")
        assert "approve" in nl_unapproved["messages"][0]["content"].lower()

        # Approve now
        approved = ReportReviewResponse.model_validate(
            client.post(
                f"/api/v1/incidents/{inc_id}/reports/{edited.reportId}/approve",
                json={
                    "expectedReportRevision": edited.reportRevision,
                    "expectedIncidentRevision": edited.sourceIncidentRevision,
                    "acknowledgeReview": True,
                },
            ).json()
        )

        # Scenario K: Ollama unavailable offline export succeeds
        app.state.generator = _StubProvider(lambda *a: (_ for _ in ()).throw(GenerationError("provider_unavailable")))
        pdf_url = f"/api/v1/incidents/{inc_id}/reports/{approved.reportId}/pdf"
        res_offline = client.get(pdf_url)
        assert res_offline.status_code == 200
        _, text_offline = _extract_pdf_text(res_offline.content)
        assert "<b>fake</b>" in text_offline
        app.state.generator = None

        # Scenario L: Concurrent PDF exports all succeed
        async def _concurrent_pdfs():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://testserver",
                cookies=client.cookies,
            ) as ac:
                return await asyncio.gather(*(ac.get(pdf_url) for _ in range(3)))

        results = asyncio.run(_concurrent_pdfs())
        assert all(r.status_code == 200 and r.content.startswith(b"%PDF-") for r in results)

        # Scenario M/N (approved): NL "Download my report" attaches approved reportReview
        nl_approved = _send_msg(client, inc_id, "nl_dl_2", "Download my report")
        assert nl_approved.get("reportReview") is not None
        assert nl_approved["reportReview"]["lifecycleState"] == "approved"
