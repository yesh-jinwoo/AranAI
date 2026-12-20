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


def test_worksheet_preserves_direct_answers_after_unclear_opening(app):
    from test_conversations import send, start

    with TestClient(app) as client:
        incident = start(client)
        path = f"/api/v1/incidents/{incident}"
        for text in ("hi", "zxdf", "Hacked social media account"):
            assert send(client, incident, text).is_success
        reply = client.post(path + "/classification/confirm", json={
            "category": "social_media_hacking", "confirmedByUser": True
        }).json()
        for field, text in [
            ("occurredAt", "Last week"), ("platform", "WhatsApp"),
            ("accountAccessible", "unknown"), ("suspects", "I don’t have one"),
            ("actionsTaken", "Nothing yet"), ("evidenceReferences", "skip"),
        ]:
            assert reply["nextField"] == field
            reply = send(client, incident, text).json()
        assert reply["conversationState"] == "ready_for_review"
        draft = client.post(path + "/report", json={"acknowledgeDisclaimer": True}).json()
        rows = [r for s in draft["sections"] for r in s["rows"]]
        facts = {r["field"]: r["value"] for r in rows if "field" in r}
        assert facts["description"] == "Hacked social media account"
        assert facts["occurredAt"] == "Last week"
        assert facts["platform"] == "WhatsApp"
        assert facts["actionsTaken"] == "Nothing yet"
        assert facts["evidenceReferences"] == "Unknown"
        assert not any(r["label"] == "Provisional classification" for r in rows)
        assert not draft["confirmed"]
        assert client.get(path + "/report").json() == draft


def test_stale_worksheet_requires_review_and_preserves_selected_edits(app):
    with TestClient(app) as client, TestClient(app) as other:
        path = "/api/v1/incidents/" + client.post("/api/v1/incidents", json={}).json()["id"]
        url = path + "/report"
        assert client.patch(path, json={"description": "Initial description", "platform": "Gmail"}).is_success
        first = client.post(url, json={"acknowledgeDisclaimer": True}).json()
        edited = client.patch(url, json={"revision": first["revision"], "changes": {
            "description": "Manually edited narrative"}}).json()
        approved = client.post(url + "/confirm", json={"revision": edited["revision"], "confirmed": True}).json()
        assert client.patch(path, json={"platform": "Outlook"}).is_success
        revision = approved["revision"]
        assert client.post(url + "/confirm", json={"revision": revision, "confirmed": True}).status_code == 409
        stale = client.get(url).json()
        assert stale["sourceChanged"] and not stale["confirmed"]
        review = stale["refresh"]
        assert {d["field"] for d in review["differences"]} == {"platform", "description"}
        payload = {"revision": revision, "sourceVersion": review["sourceVersion"],
                   "choices": {"description": "keep", "platform": "latest"}}
        assert other.patch(url, json=payload).status_code == 404
        assert client.patch(url, json={**payload, "choices": {}}).status_code == 409
        assert client.patch(url, json={**payload, "revision": first["revision"]}).status_code == 409
        assert client.patch(path, json={"platform": "WhatsApp"}).is_success
        assert client.patch(url, json=payload).status_code == 409
        payload["sourceVersion"] = client.get(url).json()["refresh"]["sourceVersion"]
        updated = client.patch(url, json=payload).json()
        assert not updated["sourceChanged"] and not updated["confirmed"]
        assert updated["revision"] != revision
        assert "Manually edited narrative" in str(updated) and "WhatsApp" in str(updated)
        assert client.get(url).json() == updated
        assert client.patch(url, json=payload).status_code == 409


def test_refresh_never_promotes_an_extracted_amount(app):
    from test_conversations import send, start

    with TestClient(app) as client:
        key = start(client)
        url = f"/api/v1/incidents/{key}/report"
        first = client.post(url, json={"acknowledgeDisclaimer": True}).json()
        assert send(client, key, "UPI fraud. I lost INR 120 on PhonePe.").is_success
        comparison = client.get(url).json()["refresh"]
        choices = {row["field"]: "latest" for row in comparison["differences"]}
        assert "financialLoss" in choices
        result = client.patch(url, json={"sourceVersion": comparison["sourceVersion"],
                                         "revision": first["revision"], "choices": choices}).json()
        rows = [row for s in result["sections"] for row in s["rows"]]
        assert any(r.get("field") == "financialLoss" and r["value"] == "Unknown" for r in rows)
        assert any(r.get("suggestedField") == "financialLoss" and r["provenance"] == "ai_suggested" for r in rows)
