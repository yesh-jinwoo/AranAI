from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models.domain import Evidence, Incident, IncidentField, Provenance, ReportGeneration


def test_owned_report_lifecycle(app):
    with TestClient(app) as owner, TestClient(app) as stranger:
        path = "/api/v1/incidents/" + owner.post("/api/v1/incidents", json={}).json()["id"]
        url = path + "/report"
        stranger.post("/api/v1/incidents", json={})
        body = {"acknowledgeDisclaimer": True}
        assert owner.get(url).status_code == 404
        assert owner.post(url, json={"acknowledgeDisclaimer": False}).status_code == 422
        assert owner.patch(path, json={"description": "சோதனை விவரம்", "financialLoss": {"amount": 0}}).is_success
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident).where(Incident.reference == owner.get(path).json()["reference"]))
            ctx = dict(incident.conversation_context)
            ctx.update(category="phishing", category_confirmed=False, category_method="prototype_ml")
            ctx["facts"]["platform"] = dict(value="Synthetic inference", status="inferred", source_message_id="fake")
            incident.conversation_context = ctx
            evidence_id = uuid4()
            db.add(Evidence(id=evidence_id, incident_id=incident.id, file_name="private-fixture.txt",
                            storage_key="fixture-storage", mime_type="text/plain", size_bytes=12,
                            analysis={"fields": [], "sha256": "fixture-digest"}))
            db.commit()
        draft = owner.post(url, json=body).json()
        assert not draft["confirmed"]
        assert owner.post(url, json=body).json() == draft
        rows = {row["label"]: row["value"] for section in draft["sections"] for row in section["rows"]}
        assert rows["Suspected category"] == rows["Affected platform"] == "Unknown"
        assert rows["Provisional classification"] != "Unavailable"
        assert rows["Reported financial loss"] == "INR 0.0"
        assert rows["Attachment reference"] == str(evidence_id)
        assert rows["Incident narrative"] == "சோதனை விவரம்"
        changes = {"timeline": "காலை அழைப்பு. OTP is 456789", "category": "Suspected phishing"}
        edit = {"changes": changes, "revision": draft["revision"]}
        confirm = {"confirmed": True, "revision": draft["revision"]}
        for method, suffix, args in [
            ("get", "", {}), ("post", "", {"json": body}), ("patch", "", {"json": edit}),
            ("post", "/confirm", {"json": confirm}), ("delete", "", {}),
        ]:
            assert getattr(stranger, method)(url + suffix, **args).status_code == 404
        edited = owner.patch(url, json=edit).json()
        assert edited["revision"] != draft["revision"]
        assert owner.post(url + "/confirm", json=confirm).status_code == 409
        confirm["revision"] = edited["revision"]
        assert owner.post(url + "/confirm", json={**confirm, "confirmed": False}).status_code == 422
        assert owner.patch(url, json={**edit, "changes": {"official": "fake"}}).status_code == 422
        final = owner.post(url + "/confirm", json=confirm).json()
        assert final["confirmed"] and final == owner.get(url).json()
        assert "காலை அழைப்பு" in str(final)
        with Session(get_engine()) as db:
            snapshot = str(db.scalar(select(ReportGeneration)).report_snapshot)
        for excluded in ["456789", "private-fixture", "fixture-storage", "fixture-digest", "Synthetic inference"]:
            assert excluded not in snapshot and excluded not in str(final)
        assert not owner.patch(url, json={**edit, "revision": final["revision"]}).json()["confirmed"]
        assert owner.delete(url).status_code == 204
        assert owner.get(url).status_code == 404
        assert owner.get(path).status_code == 200


def test_legacy_reviewed_fields_and_unconfirmed_extraction(app):
    with TestClient(app) as client:
        path = "/api/v1/incidents/" + client.post("/api/v1/incidents", json={}).json()["id"]
        with Session(get_engine()) as db:
            incident = db.scalar(select(Incident))
            db.add_all([
                IncidentField(incident_id=incident.id, field_key="description", provenance=Provenance.user,
                              value="Fixture email person@example.test"),
                IncidentField(incident_id=incident.id, field_key="platform", provenance=Provenance.ai_suggested,
                              value="Unreviewed legacy field"),
            ])
            db.commit()
        url = path + "/report"
        draft = client.post(url, json={"acknowledgeDisclaimer": True}).json()
        assert "[identifier removed]" in str(draft)
        assert "person@example" not in str(draft) and "Unreviewed legacy field" not in str(draft)
        assert client.delete(url).status_code == 204
        assert client.post(path + "/messages", json={
            "clientMessageId": "fixture-turn", "content": "UPI fraud. I lost INR 120 on PhonePe."
        }).is_success
        draft = client.post(url, json={"acknowledgeDisclaimer": True}).json()
        rows = [r for s in draft["sections"] for r in s["rows"]]
        assert next(r for r in rows if r.get("field") == "financialLoss")["value"] == "Unknown"
        suggested = next(r for r in rows if r.get("suggestedField") == "financialLoss")
        assert suggested["provenance"] == "ai_suggested" and suggested["value"] == "INR 120.0"
        assert client.patch(path, json={"platform": "Updated fixture"}).is_success
        assert client.get(url).json()["sourceChanged"]


def test_deleting_worksheet_preserves_review(app):
    with TestClient(app) as client:
        incident = client.post("/api/v1/incidents", json={}).json()["id"]
        base = f"/api/v1/incidents/{incident}"
        assert client.patch(base, json={"description": "A synthetic shop failed to deliver."}).status_code == 200
        review = client.post(base + "/reports/review", json={})
        assert review.status_code == 200
        review_url = base + "/reports/" + review.json()["reportId"]
        assert client.post(base + "/report", json={"acknowledgeDisclaimer": True}).status_code == 200
        assert client.delete(base + "/report").status_code == 204
        assert client.get(base + "/report").status_code == 404
        assert client.get(review_url).status_code == 200


def test_review_respects_explicit_language_offline(app):
    with TestClient(app) as client:
        base = "/api/v1/incidents/" + client.post("/api/v1/incidents", json={}).json()["id"]
        response = client.post(base + "/messages", json={"clientMessageId":"language", "content":"Please switch to Tamil"})
        assert response.json()["messages"][0]["generation"] == "language_preference"
        assert client.get(base).json()["description"]["value"] is None
        assert client.post(base + "/reports/review", json={}).json()["language"] == "ta"
