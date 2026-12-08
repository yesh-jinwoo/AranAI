from hashlib import sha256
import json

from app.ml.classifier import LABELS, RELEASE, TrainedDetector, load_detector
from ml.phase41.experiment import promotion
from ml.phase42.run import OUT, corpus


def test_phase42_acceptance_criteria_and_zero_leakage():
    rows = corpus()
    assert rows.case_id.is_unique
    assert not set(rows.query("split == 'external'").text) & set(rows.query("split != 'external'").text)
    assert not set(rows.query("split == 'test'").text) & set(rows.query("split != 'test'").text)

    final = json.loads((OUT / "final.json").read_text())
    assert final["eligible"] is True
    assert all(final["checks"].values()) is True
    base, new = final["metrics"]["prototype-1"], final["metrics"]["phase42"]
    assert final["checks"] == promotion(base, new, base["external"], new["external"])


def test_promoted_prototype2_release_and_gate_abstention():
    manifest = json.loads((RELEASE / "manifest.json").read_text())
    assert manifest["model_version"] == "prototype-2"
    assert sha256((RELEASE / "pipeline.joblib").read_bytes()).hexdigest() == manifest["sha256"]

    detector = load_detector()
    assert isinstance(detector, TrainedDetector)
    assert detector.gate is not None
    assert detector.scope_threshold == manifest["scope_threshold"]
    assert list(detector.model.classes_) == list(LABELS)

    # Routine banking / general queries should abstain cleanly.
    for benign in (
        "How do I check my bank account balance?",
        "When will my replacement debit card arrive?",
        "அஞ்சல் பெட்டி நிறைந்துவிட்டது பழைய கடிதங்களைச் சேமிப்பது எப்படி",
    ):
        suggestion = detector.detect(benign)
        assert suggestion.candidates == ()
        assert suggestion.method == "abstain"
