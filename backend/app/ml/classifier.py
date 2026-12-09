"""Only the release bundled with the server can be deserialized."""
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import logging
import re
from pathlib import Path

import joblib
import numpy as np

from app.agent.diagnostics import record
from app.agent.contracts import CategorySuggestion
from app.agent.detector import RuleDetector

RELEASE = Path(__file__).parent / "artifacts"
LABELS = ("email_hacking", "fake_website", "financial_fraud", "identity_theft",
          "online_harassment", "other", "phishing", "social_media_hacking")
FAMILY = {"upi_fraud": "financial_fraud", "cyberstalking": "online_harassment"}
RUNTIME_PACKAGES = ("scikit-learn", "numpy", "scipy", "joblib")
SUPPORTED_VERSIONS = ("prototype-1", "prototype-2")


class TrainedDetector:
    def __init__(self, model, threshold, gate=None, scope_threshold=0.0):
        self.model = model
        self.threshold = threshold
        self.gate = gate
        self.scope_threshold = scope_threshold
        self.rules = RuleDetector()

    def detect(self, text: str) -> CategorySuggestion:
        signals = self.rules.detect(text).candidates
        families = {FAMILY.get(code, code) for code in signals}
        if len(families) > 1:
            record(prediction="rules", fallback="mixed_rule_families")
            return CategorySuggestion(signals)
        # Respect an explicitly named legacy subtype, including short category answers.
        if signals == ("upi_fraud",) and re.match(r"^\s*upi fraud\b", text, re.I):
            record(prediction="rules", fallback="explicit_named_subtype")
            return self.rules.detect(text)
        if self.gate is not None and self.scope_threshold > 0:
            gate_classes = list(self.gate.classes_)
            in_scope_idx = gate_classes.index(True)
            scope_score = float(self.gate.predict_proba([text])[0][in_scope_idx])
            if scope_score < self.scope_threshold:
                record(inference=True, scope="below_threshold", prediction="abstain", fallback="scope_threshold")
                return CategorySuggestion((), method="abstain")
            record(inference=True, scope="accepted")
        probabilities = self.model.predict_proba([text])[0]
        index = int(np.argmax(probabilities))
        label = self.model.classes_[index]
        score = float(probabilities[index])
        record(inference=True, family=str(label))
        if score < self.threshold or (families and label not in families):
            record(prediction="abstain", fallback="family_threshold" if score < self.threshold else "rule_family_conflict")
            return CategorySuggestion((), method="abstain")
        # The model predicts families. Only the rules distinguish these two API subtypes.
        for code in FAMILY:
            if code in signals:
                record(prediction="ml_family_rule_subtype")
                return CategorySuggestion((code,), method="ml_family_rule_subtype")
        record(prediction="prototype_ml")
        return CategorySuggestion((str(label),), method="prototype_ml", confidence=score)


def load_detector():
    try:
        meta = json.loads((RELEASE / "manifest.json").read_text())
        if meta["model_version"] not in SUPPORTED_VERSIONS or meta["packages"] != {
            name: version(name) for name in RUNTIME_PACKAGES
        }:
            raise ValueError("incompatible release")
        threshold = meta["threshold"]
        scope_threshold = float(meta.get("scope_threshold", 0.0))
        if not 0 < threshold <= 1 or not 0 <= scope_threshold <= 1 or meta["labels"] != list(LABELS):
            raise ValueError("invalid release contract")
        bundle = (RELEASE / "pipeline.joblib").read_bytes()
        if sha256(bundle).hexdigest() != meta["sha256"]:
            raise ValueError("invalid checksum")
        loaded = joblib.load(BytesIO(bundle))
        if isinstance(loaded, dict) and "model" in loaded:
            model = loaded["model"]
            gate = loaded.get("gate")
        else:
            model = loaded
            gate = None
        if list(model.classes_) != list(LABELS):
            raise ValueError("incompatible labels")
        if meta["model_version"] == "prototype-2" and gate is None:
            raise ValueError("missing scope gate")
        detector = TrainedDetector(model, threshold, gate=gate, scope_threshold=scope_threshold)
        detector.version = meta["model_version"]
        return detector
    except Exception:
        logging.getLogger(__name__).warning("Classifier release unavailable. Using category rules.")
        return RuleDetector()
