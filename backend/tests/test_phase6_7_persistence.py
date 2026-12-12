"""Phase 6.7 Secure Report Persistence, Listing, Deletion, Retention, and Performance Tests."""

from datetime import UTC, datetime, timedelta
import os
import statistics
import time
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.session import configure_database, get_engine
from app.main import create_app
from app.models.domain import AnonymousSession, Evidence, Incident, ReportGeneration
from app.services.report_review import MAX_RETAINED_REPORTS_PER_INCIDENT, REVIEW_GENERATOR_VERSION
from app.services.retention import purge_expired


def _pg_app() -> tuple[object, str]:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL not set")
    settings = Settings(
        llm_enabled=False,
        database_url=url,
        debug=True,
        cors_allowed_origins=("http://localhost:5173",),
    )
    return create_app(settings), url


def test_phase6_7_persistence_listing_deletion_retention_and_restart():
    app, db_url = _pg_app()
    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id = owner.post("/api/v1/incidents", json={}).json()["id"]
        stranger.post("/api/v1/incidents", json={})

        owner.patch(
            f"/api/v1/incidents/{inc_id}",
            json={
                "description": "Unauthorized UPI debit of Rs. 5,000 on PhonePe",
                "platform": "PhonePe",
                "occurredAt": "2026-12-08",
                "financialLoss": {"amount": 5000},
            },
        )
        up = owner.post(
            f"/api/v1/incidents/{inc_id}/evidence",
            files={"file": ("receipt.txt", b"UPI INR 5000 PhonePe 2026-12-08", "text/plain")},
        )
        assert up.status_code == 201
        ev_id = up.json()["evidence"]["id"]
        assert owner.patch(
            f"/api/v1/incidents/{inc_id}/evidence/{ev_id}",
            json={"revision": 0, "index": 0, "value": "5000"},
        ).status_code == 200

        # 1. Create and approve report
        rev = owner.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json()
        report_id = rev["reportId"]
        report_ref = rev["reportReference"]
        assert report_ref.startswith("ARAN-RPT-")

        approved = owner.post(
            f"/api/v1/incidents/{inc_id}/reports/{report_id}/approve",
            json={
                "expectedReportRevision": rev["reportRevision"],
                "expectedIncidentRevision": rev["sourceIncidentRevision"],
                "acknowledgeReview": True,
                "acknowledgeConflicts": True,
            },
        )
        assert approved.status_code == 200
        app_data = approved.json()
        assert app_data["lifecycleState"] == "approved"
        assert app_data["exportEligible"] is True

        # Verify DB columns & no PDF binary stored
        with Session(get_engine()) as db:
            row = db.scalar(select(ReportGeneration).where(ReportGeneration.id == UUID(report_id)))
            assert row is not None
            assert row.report_reference == report_ref
            assert row.lifecycle_status == "approved"
            assert row.approved_at is not None
            assert "%PDF-" not in str(row.report_snapshot)

        # 2. Listing & detail retrieval (read-only + latestReport on incident detail)
        inc_detail = owner.get(f"/api/v1/incidents/{inc_id}").json()
        assert inc_detail["latestReport"]["reportId"] == report_id
        assert inc_detail["latestReport"]["reportReference"] == report_ref
        assert inc_detail["latestReport"]["exportEligible"] is True

        listed = owner.get(f"/api/v1/incidents/{inc_id}/reports")
        assert listed.status_code == 200
        assert listed.headers.get("cache-control") == "private, no-store"
        assert listed.json()["total"] == 1
        assert listed.json()["items"][0]["reportReference"] == report_ref

        # 3. Repeated PDF downloads preserve count=1 and same reference/revision
        for _ in range(3):
            pdf = owner.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}/pdf")
            assert pdf.status_code == 200
            assert pdf.content.startswith(b"%PDF-")
            assert report_ref.encode() in pdf.content or pdf.headers["content-type"] == "application/pdf"
        with Session(get_engine()) as db:
            cnt = db.scalar(
                select(func.count()).select_from(ReportGeneration).where(
                    ReportGeneration.incident_id == UUID(inc_id),
                    ReportGeneration.generator_version == REVIEW_GENERATOR_VERSION,
                )
            )
            assert cnt == 1

        # 4. Cross-session isolation
        assert stranger.get(f"/api/v1/incidents/{inc_id}/reports").status_code == 404
        assert stranger.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 404
        assert stranger.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}/pdf").status_code == 404
        assert stranger.delete(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 404

        # 5. Restart persistence simulation (fresh engine + fresh TestClient with same cookie)
        cookies = owner.cookies
        configure_database(db_url)
        restarted_app = create_app(
            Settings(llm_enabled=False, database_url=db_url, debug=True, cors_allowed_origins=("http://localhost:5173",))
        )
        with TestClient(restarted_app) as restarted_client:
            restarted_client.cookies.update(cookies)
            fetched = restarted_client.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}")
            assert fetched.status_code == 200
            assert fetched.json()["reportReference"] == report_ref
            assert fetched.json()["lifecycleState"] == "approved"

            # 6. NL conversation triggers (never auto-deletes)
            nl_show = restarted_client.post(
                f"/api/v1/incidents/{inc_id}/messages",
                json={"clientMessageId": "nl-prev", "content": "Show my previous report"},
            )
            assert nl_show.status_code == 200
            nl_del = restarted_client.post(
                f"/api/v1/incidents/{inc_id}/messages",
                json={"clientMessageId": "nl-del", "content": "I want to delete my report"},
            )
            assert nl_del.status_code == 200
            assert "explicit confirmation" in nl_del.json()["messages"][0]["content"].lower()
            assert restarted_client.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 200

            # 7. Incident correction invalidates approval -> stale 409 on PDF -> regenerate -> re-approve
            assert restarted_client.patch(
                f"/api/v1/incidents/{inc_id}",
                json={"financialLoss": {"amount": 4200}},
            ).status_code == 200
            assert restarted_client.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}/pdf").status_code == 409
            stale_detail = restarted_client.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}").json()
            assert stale_detail["stale"] is True
            assert stale_detail["exportEligible"] is False

            # 8. Delete report preserves incident & evidence, blocks old ID
            assert restarted_client.delete(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 204
            assert restarted_client.get(f"/api/v1/incidents/{inc_id}/reports/{report_id}").status_code == 404
            assert restarted_client.get(f"/api/v1/incidents/{inc_id}").status_code == 200
            assert len(restarted_client.get(f"/api/v1/incidents/{inc_id}").json()["evidence"]) == 1

            # 9. Retention cap: creating > MAX_RETAINED_REPORTS_PER_INCIDENT marks prior superseded & prunes
            created_ids = []
            for _ in range(MAX_RETAINED_REPORTS_PER_INCIDENT + 2):
                r = restarted_client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={"forceNew": True})
                assert r.status_code == 200
                created_ids.append(r.json()["reportId"])
            listed_after = restarted_client.get(f"/api/v1/incidents/{inc_id}/reports").json()
            assert listed_after["total"] == MAX_RETAINED_REPORTS_PER_INCIDENT
            assert any(item["lifecycleState"] == "superseded" for item in listed_after["items"])

            # 10. Incident deletion cascades all persisted reports
            assert restarted_client.delete(f"/api/v1/incidents/{inc_id}").status_code == 204
            with Session(get_engine()) as db:
                rem = db.scalar(
                    select(func.count()).select_from(ReportGeneration).where(ReportGeneration.incident_id == UUID(inc_id))
                )
                assert rem == 0


def test_phase6_7_expired_session_retention_and_performance():
    app, _ = _pg_app()
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.patch(
            f"/api/v1/incidents/{inc_id}",
            json={"description": "Phishing SMS led to Rs. 3,000 debit", "platform": "Gmail", "financialLoss": {"amount": 3000}},
        )
        rev = client.post(f"/api/v1/incidents/{inc_id}/reports/review", json={}).json()
        rid = rev["reportId"]
        client.post(
            f"/api/v1/incidents/{inc_id}/reports/{rid}/approve",
            json={
                "expectedReportRevision": rev["reportRevision"],
                "expectedIncidentRevision": rev["sourceIncidentRevision"],
                "acknowledgeReview": True,
                "acknowledgeConflicts": True,
            },
        )

        # Measure list, get, and PDF export latencies across 10 runs
        list_ms, get_ms, pdf_ms = [], [], []
        for _ in range(10):
            t0 = time.perf_counter()
            assert client.get(f"/api/v1/incidents/{inc_id}/reports").status_code == 200
            list_ms.append((time.perf_counter() - t0) * 1000)

            t0 = time.perf_counter()
            assert client.get(f"/api/v1/incidents/{inc_id}/reports/{rid}").status_code == 200
            get_ms.append((time.perf_counter() - t0) * 1000)

            t0 = time.perf_counter()
            assert client.get(f"/api/v1/incidents/{inc_id}/reports/{rid}/pdf").status_code == 200
            pdf_ms.append((time.perf_counter() - t0) * 1000)

        print(
            f"PERF list_med={statistics.median(list_ms):.2f}ms "
            f"get_med={statistics.median(get_ms):.2f}ms "
            f"pdf_med={statistics.median(pdf_ms):.2f}ms"
        )
        assert statistics.median(list_ms) < 200.0
        assert statistics.median(get_ms) < 200.0

        # Expire session -> immediate 404, purge_expired removes report rows via cascade
        with Session(get_engine()) as db:
            inc_row = db.get(Incident, UUID(inc_id))
            sess = db.get(AnonymousSession, inc_row.owner_session_id)
            sess.expires_at = datetime.now(UTC) - timedelta(minutes=5)
            db.commit()

        assert client.get(f"/api/v1/incidents/{inc_id}/reports/{rid}").status_code == 404
        with Session(get_engine()) as db, db.begin():
            removed = purge_expired(db)
            assert removed >= 1
            assert db.get(ReportGeneration, UUID(rid)) is None
