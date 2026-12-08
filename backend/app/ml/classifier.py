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

from app.agent.contracts import CategorySuggestion
from app.agent.detector import RuleDetector

RELEASE = Path(__file__).parent / "artifacts"
LABELS = ("email_hacking", "fake_website", "financial_fraud", "identity_theft",
          "online_harassment", "other", "phishing", "social_media_hacking")
FAMILY = {"upi_fraud": "financial_fraud", "cyberstalking": "online_harassment"}
RUNTIME_PACKAGES = ("scikit-learn", "numpy", "scipy", "joblib")


class TrainedDetector:
    def __init__(self, model, threshold):
        self.model = model
        self.threshold = threshold
        self.rules = RuleDetector()

    def detect(self, text: str) -> CategorySuggestion:
        signals = self.rules.detect(text).candidates
        families = {FAMILY.get(code, code) for code in signals}
        if len(families) > 1:
            return CategorySuggestion(signals)
        # Respect an explicitly named legacy subtype, including short category answers.
        if signals == ("upi_fraud",) and re.match(r"^\s*upi fraud\b", text, re.I):
            return self.rules.detect(text)
        probabilities = self.model.predict_proba([text])[0]
        index = int(np.argmax(probabilities))
        label = self.model.classes_[index]
        score = float(probabilities[index])
        if score < self.threshold or (families and label not in families):
            return CategorySuggestion((), method="abstain")
        # The model predicts families. Only the rules distinguish these two API subtypes.
        for code in FAMILY:
            if code in signals:
                return CategorySuggestion((code,), method="ml_family_rule_subtype")
        return CategorySuggestion((str(label),), method="prototype_ml", confidence=score)


def load_detector():
    try:
        meta = json.loads((RELEASE / "manifest.json").read_text())
        if meta["model_version"] != "prototype-1" or meta["packages"] != {
            name: version(name) for name in RUNTIME_PACKAGES
        }:
            raise ValueError("incompatible release")
        threshold = meta["threshold"]
        if not 0 < threshold <= 1 or meta["labels"] != list(LABELS):
            raise ValueError("invalid release contract")
        bundle = (RELEASE / "pipeline.joblib").read_bytes()
        if sha256(bundle).hexdigest() != meta["sha256"]:
            raise ValueError("invalid checksum")
        model = joblib.load(BytesIO(bundle))
        if list(model.classes_) != list(LABELS):
            raise ValueError("incompatible labels")
        return TrainedDetector(model, threshold)
    except Exception:
        logging.getLogger(__name__).warning("Classifier release unavailable. Using category rules.")
        return RuleDetector()
