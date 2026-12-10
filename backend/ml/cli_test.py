"""Standalone interactive CLI for testing the active ARAN AI ML model."""
import json
import sys
from time import perf_counter

import numpy as np

from app.agent.detector import CATEGORIES
from app.agent.intent import nonincident_intent
from app.agent.privacy import sanitize
from app.ml.classifier import FAMILY, RELEASE, TrainedDetector, load_detector


def count_learned_parameters(detector: TrainedDetector) -> dict[str, int]:
    cc = detector.model.calibrated_classifiers_[0]
    clf = cc.estimator.named_steps["model"]
    if hasattr(clf, "feature_log_prob_"):
        m_weights = int(clf.feature_log_prob_.size)
        m_intercepts = int(clf.class_log_prior_.size)
    else:
        m_weights = int(clf.coef_.size)
        m_intercepts = int(clf.intercept_.size)
    m_cal = sum(2 for _ in cc.calibrators)

    g_weights = 0
    g_intercepts = 0
    if detector.gate is not None:
        g_clf = detector.gate.named_steps["gate"]
        g_weights = int(g_clf.coef_.size)
        g_intercepts = int(g_clf.intercept_.size)

    return {
        "model_params": m_weights + m_intercepts + m_cal,
        "gate_params": g_weights + g_intercepts,
        "total_params": m_weights + m_intercepts + m_cal + g_weights + g_intercepts,
    }


def print_header(manifest: dict, detector: TrainedDetector) -> None:
    params = count_learned_parameters(detector)
    print("=" * 72)
    print("ARAN AI — Active ML Model Interactive CLI")
    print("=" * 72)
    print(f"Model Version   : {manifest.get('model_version', 'unknown')}")
    print(f"Algorithm       : {manifest.get('winner', 'unknown')} ({manifest.get('calibration', '')})")
    print(
        f"Learned Params  : {params['total_params']:,} "
        f"(8-class={params['model_params']:,}, scope-gate={params['gate_params']:,})"
    )
    print(
        f"Thresholds      : family >= {detector.threshold:.2f} | "
        f"scope_gate >= {detector.scope_threshold:.2f}"
    )
    print("Privacy         : Secrets are redacted in-memory before inference; nothing is saved.")
    print("Type an incident description (English, Tamil, or Thanglish), or 'exit' to quit.")
    print("=" * 72)


def evaluate_input(raw_text: str, detector: TrainedDetector) -> None:
    clean_text, redacted = sanitize(raw_text)
    if not clean_text.strip():
        print("[Notice] Input was empty after sanitization.\n")
        return

    t0 = perf_counter()
    scope_prob: float | None = None
    if detector.gate is not None:
        gate_classes = list(detector.gate.classes_)
        in_scope_idx = gate_classes.index(True)
        scope_prob = float(detector.gate.predict_proba([clean_text])[0][in_scope_idx])

    probs = detector.model.predict_proba([clean_text])[0]
    classes = list(detector.model.classes_)
    suggestion = detector.detect(clean_text)
    latency_ms = (perf_counter() - t0) * 1000.0

    intent = nonincident_intent(clean_text)
    top_idx = int(np.argmax(probs))
    top_family = str(classes[top_idx])
    top_prob = float(probs[top_idx])

    if intent is not None:
        status = f"REQUIRES CLARIFICATION (non-incident intent: {intent})"
    elif len(suggestion.candidates) > 1:
        status = "REQUIRES CLARIFICATION (multiple matching categories)"
    elif suggestion.candidates:
        status = f"ACCEPTED ({suggestion.method})"
    elif scope_prob is not None and scope_prob < detector.scope_threshold:
        status = "REJECTED (below scope gate threshold -> requires clarification)"
    else:
        status = "REJECTED (below family confidence threshold -> requires clarification)"

    print("-" * 72)
    if redacted:
        print(f"Redacted Input  : {clean_text}")
    if scope_prob is not None:
        print(f"Scope Gate Prob : {scope_prob:.4f} (threshold >= {detector.scope_threshold:.2f})")
    else:
        print("Scope Gate Prob : N/A (no scope gate in release)")

    if suggestion.candidates:
        pred_codes = ", ".join(
            f"{code} ({CATEGORIES.get(code, code)})" for code in suggestion.candidates
        )
        print(f"Predicted Cat   : {pred_codes}")
    else:
        print(f"Predicted Cat   : None (top raw family: {top_family} @ {top_prob:.4f})")

    print(f"Decision Status : {status}")
    print(f"Thresholds      : family >= {detector.threshold:.2f} | scope >= {detector.scope_threshold:.2f}")
    print(f"CPU Latency     : {latency_ms:.3f} ms")
    print("All 8 Category Scores:")
    for idx in np.argsort(-probs):
        code = str(classes[idx])
        label = CATEGORIES.get(code, code)
        print(f"  {code:<22s} ({label:<28s}): {float(probs[idx]):.4f}")
    print("-" * 72 + "\n")


def main() -> int:
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    manifest = json.loads((RELEASE / "manifest.json").read_text(encoding="utf-8"))
    detector = load_detector()
    if not isinstance(detector, TrainedDetector):
        print("Error: Active trained model artifact could not be loaded (fell back to rules).", file=sys.stderr)
        return 1

    print_header(manifest, detector)

    while True:
        try:
            raw = input("aran-ml> ").strip()
        except EOFError:
            print("\nExiting.")
            break
        if not raw:
            continue
        if raw.lower() in {"exit", "quit"}:
            print("Exiting.")
            break
        evaluate_input(raw, detector)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
