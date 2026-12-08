from hashlib import sha256
import json
from io import BytesIO
import os
import uuid

from fastapi.testclient import TestClient
import joblib
import pandas as pd
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.contracts import Context
from app.agent.engine import Engine
from app.agent.intent import nonincident_intent
from app.core.config import Settings
from app.db.session import get_engine
from app.main import create_app
from app.ml.classifier import LABELS, RELEASE
from app.models.domain import Incident, Message
from ml.phase41.prepare import FIELDS, ROOT, validate
from ml.phase41.experiment import OUT, decisions
from test_conversations import start, send


def test_manifest_source_boundaries_and_release():
    meta = json.loads((ROOT / "dataset.json").read_text())
    prepared = ROOT / "prepared.tsv"
    assert sha256(prepared.read_bytes()).hexdigest() == meta["sha256"]
    data = pd.read_csv(prepared, sep="\t")
    for name, source in meta["files"].items():
        part = data[data.source == name]
        assert len(part) == source["accepted"] == source["original"] - source["rejected"]
        assert source["licence"] and source["origin"]
    assert set(data[data.source == "clinc"].split) == {"train"}
    assert set(data[data.source == "banking77"].split) == {"external"}
    assert len(data[data.split == "test"].query("label != 'clarify'")) == 48
    rollback = ROOT / "rollback" / "prototype-1" / "pipeline.joblib"
    assert sha256(rollback.read_bytes()).hexdigest() == "69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5"


def test_duplicate_conflict_missing_and_redaction():
    rows = pd.DataFrame([
        ["a", "train", "en", "phishing", "A message requests verification code: 482937", "cases"],
        ["b", "test", "en", "phishing", "A message requests verification code: 482936!", "cases"],
        ["c", "test", "en", "clarify", None, "probes"],
    ], columns=FIELDS)
    clean, exclusions = validate(rows)
    assert len(clean) == 1 and "482937" not in clean.text.iloc[0]
    assert exclusions == {"duplicate": 1, "empty": 1}
    rows.loc[1, "label"] = "other"
    with pytest.raises(ValueError, match="Conflicting duplicate"):
        validate(rows)


def test_candidate_bundle_and_multilingual_holdout():
    report = json.loads((OUT / "comparison.json").read_text())
    winner = report["candidates"][report["winner"]]
    contents = (OUT / winner["artifact"]).read_bytes()
    assert sha256(contents).hexdigest() == winner["sha256"]
    bundle = joblib.load(BytesIO(contents))
    cases = pd.read_csv(ROOT / "prepared.tsv", sep="\t")
    holdout = cases[cases.split == "test"]
    predictions = decisions(bundle["model"], bundle["gate"], holdout, winner["threshold"])
    for language in ["ta", "tanglish", "en"]:
        mask = holdout.language == language
        assert (predictions[mask] == holdout[mask].label).sum() > 0
    assert list(bundle["model"].classes_) == list(LABELS)
    assert report["eligible"] == all(report["promotion_checks"].values())


@pytest.mark.parametrize("choice,code", [
    ("payment fraud", "financial_fraud"), ("phishing", "phishing"),
    ("social media account hacking", "social_media_hacking"), ("email account compromise", "email_hacking"),
    ("identity misuse", "identity_theft"), ("harassment", "online_harassment"),
    ("shopping fraud", "fake_website"), ("other cybercrime", "other"),
])
def test_clarification_choices(choice, code, app):
    with TestClient(app) as client:
        incident = start(client)
        assert send(client, incident, "I need help").json()["nextField"] == "category"
        result = send(client, incident, choice).json()
        assert result["classification"]["category"]["code"] == code
        assert result["classification"]["status"] == "confirmed" and result["nextField"] != "category"
        assert result["classification"]["confidence"] is None


@pytest.mark.parametrize("text", [
    "I sent money to the wrong recipient by mistake",
    "Naan thaan pay pannen thappa vera contact ku anuppiten by mistake",
    "தவறுதலாக நானே நண்பருக்கு பணம் அனுப்பினேன்",
    "What is phishing for a classroom project?",
])
def test_nonincident_routing(text):
    ctx = Context()
    engine = Engine()
    replies = engine.turn(ctx, text, "synthetic-id")
    assert ctx.category is None and not ctx.facts
    assert "describe" in " ".join(replies)
    assert not nonincident_intent("I paid the wrong person because they impersonated my manager")


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="Isolated PostgreSQL required")
def test_verification_code_removed_before_inference_response_and_postgres(monkeypatch, caplog):
    app = create_app(Settings(database_url=os.environ["TEST_DATABASE_URL"]))
    detector = app.state.agent.detector
    original = detector.detect
    observed = []

    def capture(text):
        observed.append(text)
        return original(text)
    monkeypatch.setattr(detector, "detect", capture)
    marker = "482937"
    with TestClient(app) as client:
        incident = start(client)
        result = send(client, incident, f"My one-time verification code is {marker}")
        assert result.status_code == 200 and marker not in result.text
        assert observed and "[sensitive value removed]" in observed[0] and marker not in observed[0]
        with Session(get_engine()) as session:
            key = uuid.UUID(incident)
            assert marker not in str(session.get(Incident, key).conversation_context)
            messages = session.scalars(select(Message).where(Message.incident_id == key)).all()
            assert messages and all(marker not in m.content + str(m.turn_result) for m in messages)
        assert marker not in caplog.text
        assert client.delete(f"/api/v1/incidents/{incident}").status_code == 204
