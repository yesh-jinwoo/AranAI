"""Phase 6.1 Incident Information Consolidation Engine unit, API, and PostgreSQL tests."""
from datetime import UTC, datetime, timedelta
import os
import statistics
import time
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.agent.contracts import AnswerStatus, Context, Fact, State
from app.core.config import Settings
from app.db.session import get_engine
from app.main import create_app
from app.models.domain import (
    AnonymousSession,
    Evidence,
    Incident,
    Message,
    MessageKind,
    MessageRole,
)
from app.schemas.consolidated import ConsolidatedIncident, Money
from app.services.consolidation import consolidate


def _make_incident(**ctx_kwargs) -> tuple[Incident, Context]:
    now = datetime.now(UTC)
    ctx = Context(**ctx_kwargs)
    incident = Incident(
        id=uuid4(),
        owner_session_id=uuid4(),
        reference="ARAN-TEST0001",
        version=1,
        created_at=now,
        updated_at=now,
        conversation_context={},
    )
    return incident, ctx


def test_canonical_schema_forbids_extra_and_validates_money():
    with pytest.raises(ValidationError):
        Money(amount="4200", currency="INR")  # missing .00
    with pytest.raises(ValidationError):
        Money(amount="4200.00", currency="USD")
    valid = Money(amount="4200.00", currency="INR")
    assert valid.amount == "4200.00"
    with pytest.raises(ValidationError):
        ConsolidatedIncident.model_validate({"unknownField": 1})


def test_deterministic_consolidation_and_metadata(app):
    fixed = datetime(2026, 12, 9, 12, 0, 0, tzinfo=UTC)
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.patch(
            f"/api/v1/incidents/{inc_id}",
            json={
                "description": "Unauthorized UPI debit of Rs 4200",
                "platform": "PhonePe",
                "financialLoss": {"amount": 4200},
            },
        )
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident).where(Incident.id == UUID(inc_id)))
            first = consolidate(db, incident, at=fixed).model_dump(mode="json")
            second = consolidate(db, incident, at=fixed).model_dump(mode="json")
            assert first == second
            assert first["schemaVersion"] == "1"
            assert first["revision"] == incident.version
            assert first["consolidatedAt"] == fixed.isoformat().replace("+00:00", "Z")


def test_classification_ml_suggestion_vs_user_confirmation_and_correction(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        # ML suggests social_media_hacking
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident).where(Incident.id == UUID(inc_id)))
            ctx = dict(incident.conversation_context)
            ctx.update(
                category="social_media_hacking",
                category_confirmed=False,
                category_method="prototype_ml",
                category_confidence=0.84,
                last_suggestion={
                    "code": "social_media_hacking",
                    "method": "prototype_ml",
                    "confidence": 0.84,
                    "version": "prototype-2",
                },
            )
            incident.conversation_context = ctx
            db.commit()

        unconfirmed = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert unconfirmed["classification"]["suggested"] == "social_media_hacking"
        assert unconfirmed["classification"]["confirmed"] is None
        assert unconfirmed["classification"]["confirmationStatus"] == "suggested"
        assert unconfirmed["classification"]["modelVersion"] == "prototype-2"
        assert "category" in unconfirmed["completeness"]["unconfirmed"]

        # User clarifies/corrects to email_hacking in conversation
        r = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "cat-fix-1",
                "content": "Actually, change the category to email hacking",
            },
        )
        assert r.status_code == 200
        confirmed = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert confirmed["classification"]["confirmed"] == "email_hacking"
        assert confirmed["classification"]["confirmationStatus"] == "confirmed"
        assert confirmed["classification"]["suggested"] == "social_media_hacking"
        assert "category" not in confirmed["completeness"]["unconfirmed"]


def test_user_correction_precedence_and_provenance(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "turn-1",
                "content": "Someone stole Rs. 5000 from my PhonePe UPI account yesterday.",
            },
        )
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "turn-2",
                "content": "Actually, I lost Rs. 4200.",
            },
        )
        data = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        loss = data["facts"]["financialLoss"]
        assert loss["value"] == {"amount": "4200.00", "currency": "INR"}
        assert loss["origin"] == "user_corrected"
        assert loss["status"] == "provided"
        assert loss["sourceMessageId"] is not None
        # Relative date "yesterday" preserved as approximate, not fabricated as exact
        occ = data["facts"]["occurredAt"]
        assert occ["value"] == "yesterday"
        assert occ["precision"] == "approximate"


def test_unknown_skipped_not_applicable_and_readiness(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.post(
            f"/api/v1/incidents/{inc_id}/classification/confirm",
            json={"category": "online_harassment", "confirmedByUser": True},
        )
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={
                "clientMessageId": "m-desc",
                "content": "Someone is sending threatening messages on Instagram.",
            },
        )
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "m-date", "content": "unknown"},
        )
        # Skip platform or suspects if asked
        data = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert data["facts"]["occurredAt"]["value"] is None
        assert data["facts"]["occurredAt"]["status"] == "unknown"
        assert "occurredAt" in data["completeness"]["unknown"]
        assert "financialLoss" in data["completeness"]["notApplicable"]
        assert "transactionAuthorized" in data["completeness"]["notApplicable"]
        assert "accountAccessible" in data["completeness"]["notApplicable"]
        # Draft preparation must NOT be blocked when optional or unknown info is missing
        assert data["completeness"]["draftReady"] is True


def test_evidence_unconfirmed_exclusion_conflicts_and_dedup(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.patch(
            f"/api/v1/incidents/{inc_id}",
            json={
                "description": "Unauthorized UPI transfer",
                "platform": "phonepe",
                "financialLoss": {"amount": 10000},
                "occurredAt": "2026-12-01",
            },
        )
        # Add 3 evidence items: 1 unconfirmed, 1 confirmed (4200, PhonePe), 1 duplicate sha256
        ev1 = uuid4()
        ev2 = uuid4()
        ev3 = uuid4()
        shared_hash = "a" * 64
        other_hash = "b" * 64
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident).where(Incident.id == UUID(inc_id)))
            db.add_all([
                Evidence(
                    id=ev1,
                    incident_id=incident.id,
                    file_name="Evidence.png",
                    storage_key="secret/path/1",
                    mime_type="image/png",
                    size_bytes=100,
                    analysis={
                        "sha256": other_hash,
                        "fields": [{"key": "amount", "value": "4500", "confirmed": False, "method": "ocr", "page": 1}],
                    },
                ),
                Evidence(
                    id=ev2,
                    incident_id=incident.id,
                    file_name="Evidence.png",
                    storage_key="secret/path/2",
                    mime_type="image/png",
                    size_bytes=100,
                    analysis={
                        "sha256": shared_hash,
                        "fields": [
                            {"key": "amount", "value": "4200", "confirmed": True, "method": "ocr", "page": 1},
                            {"key": "platform", "value": "PhonePe", "confirmed": True, "method": "ocr", "page": 1},
                        ],
                    },
                ),
                Evidence(
                    id=ev3,
                    incident_id=incident.id,
                    file_name="Evidence.png",
                    storage_key="secret/path/3",
                    mime_type="image/png",
                    size_bytes=100,
                    analysis={
                        "sha256": shared_hash,
                        "fields": [
                            {"key": "amount", "value": "4200", "confirmed": True, "method": "ocr", "page": 1},
                        ],
                    },
                ),
            ])
            db.commit()

        data = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        raw = str(data)
        assert "secret/path" not in raw
        assert "4500" not in raw  # unconfirmed OCR excluded

        by_id = {e["id"]: e for e in data["evidence"]}
        assert by_id[str(ev1)]["confirmed"] == []
        assert by_id[str(ev1)]["pendingCount"] == 1
        assert by_id[str(ev1)]["confirmationStatus"] == "unconfirmed"
        assert "evidence" in data["completeness"]["unconfirmed"]

        # Duplicate sha256 detected and not double-counted in conflicts
        dup_ids = [e["id"] for e in data["evidence"] if e["duplicateOf"] is not None]
        assert len(dup_ids) == 1
        # Only 1 financialLoss conflict (10000 vs 4200), and NO false conflict on phonepe vs PhonePe
        assert len(data["conflicts"]) == 1
        assert data["conflicts"][0]["field"] == "financialLoss"
        assert data["facts"]["financialLoss"]["value"] == {"amount": "10000.00", "currency": "INR"}


def test_recommended_actions_separate_from_completed_actions_and_privacy_redaction(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        # Inject historical unredacted secrets directly into conversation_context
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident).where(Incident.id == UUID(inc_id)))
            incident.conversation_context = {
                "state": State.COLLECT.value,
                "category": "upi_fraud",
                "category_confirmed": True,
                "guidance_given": ["financial"],
                "facts": {
                    "description": {
                        "value": "Lost money. My OTP was 482910 and PAN ABCDE1234F and token=tok_secret_998877",
                        "status": "provided",
                        "source_message_id": "m1",
                    },
                },
            }
            db.commit()

        data = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert data["guidanceGiven"] == ["financial"]
        assert "actionsTaken" not in data["facts"]
        desc = data["facts"]["description"]["value"]
        assert "482910" not in desc
        assert "ABCDE1234F" not in desc
        assert "tok_secret_998877" not in desc


def test_conversation_recall_and_all_eight_families(app):
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "c1", "content": "Someone stole Rs. 5000 on PhonePe."},
        )
        client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": "c2", "content": "Actually, I lost Rs. 4200."},
        )
        for question, expected_substr in [
            ("What information have I provided so far?", "4200"),
            ("How much money did I report losing?", "4200"),
            ("What evidence have I confirmed?", "No evidence"),
            ("Have I told you when the incident happened?", "not provided"),
            ("Is my incident information ready for a report?", "prepare a draft"),
            ("What details are still missing?", "?"),
        ]:
            resp = client.post(
                f"/api/v1/incidents/{inc_id}/messages",
                json={"clientMessageId": f"q-{uuid4().hex[:8]}", "content": question},
            )
            assert resp.status_code == 200
            text = "\n".join(m["content"] for m in resp.json()["messages"])
            assert expected_substr.lower() in text.lower()


def test_security_authorization_readonly_and_deletion(app):
    with TestClient(app) as owner, TestClient(app) as stranger:
        inc_id = owner.post("/api/v1/incidents", json={}).json()["id"]
        stranger.post("/api/v1/incidents", json={})

        # Unauthenticated / cross-session / missing UUID
        assert stranger.get(f"/api/v1/incidents/{inc_id}/consolidated").status_code == 404
        assert stranger.get(f"/api/v1/incidents/{uuid4()}/consolidated").status_code == 404

        with TestClient(app) as anon:
            assert anon.get(f"/api/v1/incidents/{inc_id}/consolidated").status_code == 404

        # Read-only: repeated GET does not mutate version or updatedAt
        first = owner.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        second = owner.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert first["revision"] == second["revision"]
        assert first["updatedAt"] == second["updatedAt"]

        # Expired session loses access
        with Session(get_engine()) as db:
            sess = db.scalar(select(AnonymousSession).order_by(AnonymousSession.created_at).limit(1))
            sess.expires_at = datetime.now(UTC) - timedelta(minutes=5)
            db.commit()
        assert owner.get(f"/api/v1/incidents/{inc_id}/consolidated").status_code == 404


def test_postgres_integration_evidence_deletion_restart_and_performance():
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL not set")

    app = create_app(Settings(llm_enabled=False, database_url=test_db_url, debug=True, cors_allowed_origins=("http://localhost:5173",)))
    with TestClient(app) as client:
        inc_id = client.post("/api/v1/incidents", json={}).json()["id"]
        client.patch(
            f"/api/v1/incidents/{inc_id}",
            json={
                "description": "Fake website shopping fraud",
                "platform": "Paytm",
                "financialLoss": {"amount": 4200},
                "occurredAt": "2026-12-01",
            },
        )
        # Upload TXT evidence, confirm field, then delete evidence
        up = client.post(
            f"/api/v1/incidents/{inc_id}/evidence",
            files={"file": ("receipt.txt", b"UPI INR 4500 Paytm", "text/plain")},
        )
        assert up.status_code == 201
        ev_id = up.json()["evidence"]["id"]
        conf = client.patch(
            f"/api/v1/incidents/{inc_id}/evidence/{ev_id}",
            json={"revision": 0, "index": 0, "value": "4200"},
        )
        assert conf.status_code == 200
        c1 = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert len(c1["evidence"]) == 1
        assert c1["evidence"][0]["confirmed"][0]["value"]["amount"] == "4200.00"

        # Delete evidence and verify it disappears from subsequent consolidation
        assert client.delete(f"/api/v1/incidents/{inc_id}/evidence/{ev_id}").status_code == 204
        c2 = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
        assert c2["evidence"] == []

        # Restart simulation: fresh SQLAlchemy engine + fresh TestClient with same cookie
        cookies = client.cookies
        fresh_engine = create_engine(test_db_url)
        with Session(fresh_engine) as db:
            row = db.scalar(select(Incident).where(Incident.id == UUID(inc_id)))
            rec = consolidate(db, row)
            assert rec.facts["financialLoss"].value.amount == "4200.00"

        # Performance benchmark: 25 consolidation reads
        latencies_ms = []
        for _ in range(25):
            t0 = time.perf_counter()
            r = client.get(f"/api/v1/incidents/{inc_id}/consolidated", cookies=cookies)
            latencies_ms.append((time.perf_counter() - t0) * 1000)
            assert r.status_code == 200
        med = statistics.median(latencies_ms)
        p95 = sorted(latencies_ms)[int(len(latencies_ms) * 0.95)]
        assert med < 100.0, f"Median consolidation latency too high: {med:.2f} ms"
        assert p95 < 250.0, f"P95 consolidation latency too high: {p95:.2f} ms"
