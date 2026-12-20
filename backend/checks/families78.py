"""Evaluate the deployed detector interface separately from chat routing."""

import sys

from app.agent.diagnostics import trace_turn
from app.ml.classifier import FAMILY, load_detector

detector = load_detector()
assert getattr(detector, "version", None) == "prototype-2"
for line in sys.stdin:
    expected, lang, prompt = line.strip().split("|")
    with trace_turn(detector) as trace:
        result = detector.detect(prompt)
    found = ",".join(FAMILY.get(c, c) for c in result.candidates) or "abstain"
    print(expected, lang, found, trace["prediction"], trace["fallback"] or "-", sep="|")
