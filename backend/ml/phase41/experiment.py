"""Train into a separate directory. Evaluation never publishes a release."""
from datetime import date
from hashlib import sha256
from importlib.metadata import version
import json


import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.ml.classifier import LABELS, FAMILY, RUNTIME_PACKAGES, TrainedDetector, load_detector
from app.ml.features import features
from ml.train import MODELS, fit_candidate, evaluate
from ml.phase41.prepare import ROOT
from ml.phase41.report import render

OUT = ROOT / "results"


def train_gate(rows):
    # Binary, internal scope decision. No gate score or ninth class reaches the API.
    gate = Pipeline([("features", features(True)), ("gate", LogisticRegression(
        C=2, class_weight="balanced", random_state=41, max_iter=500))])
    return gate.fit(rows.text, rows.label != "clarify")


def decisions(model, gate, rows, threshold):
    detector = TrainedDetector(model, threshold)
    permitted = gate.predict(rows.text) if gate is not None else [True] * len(rows)
    predictions = []
    for text, allowed in zip(rows.text, permitted):
        candidates = detector.detect(text).candidates if allowed else ()
        code = candidates[0] if len(candidates) == 1 else None
        predictions.append(FAMILY.get(code, code))
    return np.array(predictions, dtype=object)


def counts(rows, predicted):
    actual = rows.label.to_numpy()
    accepted = predicted != None  # noqa: E711 (vectorized)
    incidents = actual != "clarify"
    return dict(incidents=int(incidents.sum()), probes=int((~incidents).sum()),
                correct=int((accepted & (predicted == actual)).sum()),
                wrong=int((accepted & incidents & (predicted != actual)).sum()),
                false_accept=int((accepted & ~incidents).sum()),
                abstained=int((~accepted & incidents).sum()))


def assess(model, gate, rows, threshold):
    positive = rows[rows.label != "clarify"]
    result = evaluate(model, positive)
    outputs = decisions(model, gate, rows, threshold)
    result["decisions"] = counts(rows, outputs)
    result["by_language"] = {}
    for lang, group in rows.groupby("language"):
        mask = rows.language == lang
        incident = group[group.label != "clarify"]
        predicted = model.predict(incident.text)
        result["by_language"][lang] = dict(n=len(group), incidents=len(incident),
            forced_accuracy=float(np.mean(predicted == incident.label)), **{"decisions": counts(group, outputs[mask])})
    return result


def thresholds(model, gate, rows):
    # Validation only. Cache vocabulary transforms/scores by scoring each row once.
    proposal = TrainedDetector(model, 0)
    permitted = gate.predict(rows.text)
    results = []
    scores = model.predict_proba(rows.text).max(axis=1)
    for i, text in enumerate(rows.text):
        suggestion = proposal.detect(text)
        if suggestion.method == "deterministic_rules" and len(suggestion.candidates) == 1:
            scores[i] = 1.
        code = suggestion.candidates[0] if permitted[i] and len(suggestion.candidates) == 1 else None
        results.append(FAMILY.get(code, code))
    grid = {}
    for t in np.arange(.25, .96, .05).round(2):
        grid[t] = counts(rows, np.where(scores >= t, np.array(results, dtype=object), None))
    def utility(t):
        s = grid[t]
        return (s["correct"] - 4*s["wrong"] - 5*s["false_accept"], -s["false_accept"], t)
    return max(grid, key=utility), grid


def promotion(old, new, old_external, new_external):
    # Fixed before training. Guard the individual classes as well as the average.
    o, n = old["decisions"], new["decisions"]
    return {
        "macro_f1_gain_at_least_0.03": new["classes"]["macro avg"]["f1-score"] >= old["classes"]["macro avg"]["f1-score"] + .03,
        "no_class_loses_recall": all(new["classes"][c]["recall"] >= old["classes"][c]["recall"] for c in LABELS),
        "no_additional_accepted_errors": n["wrong"] <= o["wrong"] and n["false_accept"] <= o["false_accept"],
        "more_correct_suggestions": n["correct"] > o["correct"],
        "external_no_regression": all(new_external[k] <= old_external[k] for k in ["wrong", "false_accept"])
                                  and new_external["correct"] >= old_external["correct"],
    }


def run():
    manifest = json.loads((ROOT / "dataset.json").read_text())
    path = ROOT / "prepared.tsv"
    if sha256(path.read_bytes()).hexdigest() != manifest["sha256"]:
        raise ValueError("Prepared corpus checksum mismatch")
    rows = pd.read_csv(path, sep="\t")
    train, val = (rows[rows.split == name] for name in ["train", "validation"])
    positive = train[train.label != "clarify"]
    gate = train_gate(train)
    OUT.mkdir(exist_ok=True)
    candidates, models = {}, {}
    for name in MODELS:
        model, setup = fit_candidate(name, positive)
        models[name] = model
        t, grid = thresholds(model, gate, val)
        safe_name = name.lower().replace(" ", "-")
        artifact = OUT / (safe_name + ".joblib")
        joblib.dump({"model": model, "gate": gate}, artifact, compress=3)
        candidates[name] = dict(config=setup, threshold=t, grid=grid,
            validation=assess(model, gate, val, t), artifact=artifact.name,
            bytes=artifact.stat().st_size, sha256=sha256(artifact.read_bytes()).hexdigest())
    winner = max(candidates, key=lambda k: (candidates[k]["validation"]["classes"]["macro avg"]["f1-score"],
                                             -candidates[k]["validation"]["log_loss"]))
    selection = candidates[winner]
    # Only the validation winner and incumbent see the independent evaluation sets.
    test, external = (rows[rows.split == name] for name in ["test", "external"])
    old = load_detector()
    if not isinstance(old, TrainedDetector):
        raise RuntimeError("Baseline artifact unavailable")
    metrics = {}
    for name, model, scope, threshold in [("prototype-1", old.model, None, old.threshold),
                                          ("challenger", models[winner], gate, selection["threshold"])]:
        metrics[name] = assess(model, scope, test, threshold)
        metrics[name]["banking77"] = counts(external, decisions(model, scope, external, threshold))
    base, new = metrics.values()
    checks = promotion(base, new, base["banking77"], new["banking77"])
    report = dict(model_version="experiment-4.1", dataset=manifest["sha256"], training_date=date.today().isoformat(),
        packages={n: version(n) for n in RUNTIME_PACKAGES}, labels=LABELS, seed=41, candidates=candidates,
        winner=winner, evaluation=metrics, promotion_checks=checks, eligible=all(checks.values()))
    (OUT / "comparison.json").write_text(json.dumps(report, indent=2) + "\n")
    fig, (matrix, curve) = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    matrix.imshow(new["matrix"], cmap="Blues")
    matrix.set(xticks=range(8), yticks=range(8), xticklabels=LABELS, yticklabels=LABELS,
               xlabel="Predicted", ylabel="Actual", title="Challenger · synthetic final cases")
    matrix.tick_params(axis="x", labelrotation=75)
    for i, row in enumerate(new["matrix"]):
        for j, count in enumerate(row):
            matrix.text(j, i, str(count), ha="center", va="center", color="white" if count >= 4 else "black")
    grid = selection["grid"]
    curve.plot(list(grid), [s["correct"] for s in grid.values()], label="Correct suggestions")
    curve.plot(list(grid), [s["wrong"]+s["false_accept"] for s in grid.values()], label="Errors + false accepts")
    curve.axvline(selection["threshold"], linestyle=":", color="grey")
    curve.set(xlabel="Confidence threshold", ylabel="Validation cases", title="Validation operating points")
    curve.legend()
    fig.savefig(OUT / "comparison.png", dpi=140)
    plt.close(fig)
    render(report)
    print(winner, selection["threshold"], checks)


if __name__ == "__main__":
    run()
