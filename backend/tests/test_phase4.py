from hashlib import sha256
import json
import os
import uuid

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.agent.contracts import CategorySuggestion
from app.agent.detector import RuleDetector
from app.db.session import get_engine
from app.ml import classifier
from app.ml.features import features, normalize
from ml import train
from test_conversations import send, start


@pytest.fixture(scope="module")
def release():
    detector = classifier.load_detector()
    assert isinstance(detector, classifier.TrainedDetector)
    return detector


def test_preprocessing_and_training_only_vocabulary():
    assert normalize("  ＵＰＩ\t DIDN’T  ") == "upi didn't"
    union = features(True).fit(["I didn't approve a payment!", "unknown login"])
    words = union.transformer_list[0][1]
    assert "didn't approve" in words.vocabulary_
    assert "never" not in words.vocabulary_
    assert union.transform(["never approved this paymnt!"]).nnz > 0


def test_data_integrity_and_release_lineage(release):
    cases, probes = train.corpus()
    manifest = json.loads((classifier.RELEASE / "manifest.json").read_text())
    for path in (train.ROOT / "data").glob("*.tsv"):
        assert sha256(path.read_bytes()).hexdigest() == manifest["data_sha256"][path.name]
    for split, size in {"train": 12, "validation": 4, "pilot": 4, "test": 5}.items():
        assert (cases[cases.split == split].groupby("label").size() == size).all()
    assert set(probes.split) == {"validation", "pilot", "test"}
    words = release.model.calibrated_classifiers_[0].estimator["features"].transformer_list[0][1]
    assert "university" not in words.vocabulary_  # Only in the held-out phishing case.


@pytest.mark.parametrize("name", train.MODELS)
def test_candidate_training(name):
    cases, _ = train.corpus()
    fitted, config = train.fit_candidate(name, cases[cases.split == "train"])
    assert config["cv_macro_f1"] > 0
    probabilities = fitted.predict_proba(["Cannot access my mailbox"])
    assert probabilities.shape == (1, 8)
    assert sum(probabilities[0]) == pytest.approx(1)


# Contract examples from the training split; held-out quality is measured separately.
@pytest.mark.parametrize("text, expected", [
    ("A debit I never authorised appeared on my bank statement", "financial_fraud"),
    ("A text pretending to be my bank wants me to verify a login", "phishing"),
    ("My Instagram is posting stories without me", "social_media_hacking"),
    ("Mail from my inbox has been forwarded to a stranger", "email_hacking"),
    ("Someone used my name to take out a loan", "identity_theft"),
    ("A user keeps sending threatening messages after I blocked them", "online_harassment"),
    ("I paid a web shop and the order never arrived", "fake_website"),
    ("All my files are encrypted and a ransom note appeared", "other"),
    ("fake shoppng order never arrived", "fake_website"),
    ("KYC expiry SMS vandhuchu link suspicious ah irukku", "phishing"),
])
def test_trained_suggestions(release, text, expected):
    suggestion = release.detect(text)
    assert suggestion.candidates == (expected,)
    assert suggestion.method == "prototype_ml" and suggestion.confidence >= release.threshold


@pytest.mark.parametrize("text", ["I have an account", "zxqx zzxxqq", "How tall is a giraffe?"])
def test_abstention(release, text):
    assert not release.detect(text).candidates


@pytest.mark.parametrize("failure", ["missing", "corrupt", "incompatible"])
def test_safe_artifact_fallback(monkeypatch, tmp_path, failure):
    original = classifier.RELEASE
    if failure != "missing":
        metadata = json.loads((original / "manifest.json").read_text())
        if failure == "incompatible":
            metadata["packages"]["scikit-learn"] = "unavailable"
        (tmp_path / "manifest.json").write_text(json.dumps(metadata))
        (tmp_path / "pipeline.joblib").write_bytes(b"invalid")
    monkeypatch.setattr(classifier, "RELEASE", tmp_path)
    monkeypatch.setattr(classifier.joblib, "load", lambda *_: pytest.fail("Loaded unverified bytes"))
    fallback = classifier.load_detector()
    assert isinstance(fallback, RuleDetector)
    assert fallback.detect("suspicious email").candidates == ("phishing",)


def test_uncertain_incident_still_receives_safety_and_clarification(app):
    with TestClient(app) as client:
        incident = start(client)
        result = send(client, incident, "UPI fraud and phishing and blackmail threats").json()
        assert result["classification"] is None and result["nextField"] == "category"
        replies = " ".join(row["content"] for row in result["messages"])
        assert "bank" in replies and "danger" in replies and "clarify" in replies


def test_only_sanitized_incident_goes_to_model(app, monkeypatch):
    observed = []
    def capture(text):
        observed.append(text)
        return CategorySuggestion(("phishing",), method="prototype_ml", confidence=.83)
    monkeypatch.setattr(app.state.agent.detector, "detect", capture)
    with TestClient(app) as client:
        incident = start(client)
        reply = send(client, incident, "A strange login page. My OTP is 123456").json()
        assert len(observed) == 1 and "123456" not in observed[0]
        assert reply["classification"]["confidence"] == .83
        send(client, incident, "yesterday evening")
        client.post(f"/api/v1/incidents/{incident}/classification/confirm",
                    json={"category": "identity_theft", "confirmedByUser": True})
        reply = send(client, incident, "My Facebook inbox also looks unusual").json()
        assert len(observed) == 1
        assert reply["classification"]["category"]["code"] == "identity_theft"
        assert reply["classification"]["confidence"] is None


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="Isolated PostgreSQL required")
def test_persisted_ml_proposal_after_restart():
    from app.core.config import Settings
    from app.main import create_app
    from app.models.domain import Incident

    settings = Settings(database_url=os.environ["TEST_DATABASE_URL"])
    with TestClient(create_app(settings)) as client:
        incident = start(client)
        cookies = dict(client.cookies)
        result = send(client, incident, "My Instagram is posting stories without me").json()
        proposal = result["classification"]
        assert proposal["category"]["code"] == "social_media_hacking"
        assert proposal["confidence"] >= .7
        with Session(get_engine()) as db:
            ctx = db.get(Incident, uuid.UUID(incident)).conversation_context
            assert ctx["category_method"] == "prototype_ml"
    with TestClient(create_app(settings)) as restarted:
        restarted.cookies.update(cookies)
        assert restarted.get(f"/api/v1/incidents/{incident}").json()["classification"] == proposal
        assert restarted.delete(f"/api/v1/incidents/{incident}").status_code == 204
