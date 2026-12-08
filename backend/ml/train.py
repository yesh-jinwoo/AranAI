"""Run from backend with python -m ml.train. Only offline inputs are used."""
from difflib import SequenceMatcher
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from time import perf_counter

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, log_loss
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.ml.classifier import LABELS, RELEASE, RUNTIME_PACKAGES
from app.ml.features import features, normalize

ROOT = Path(__file__).resolve().parent
SEED = 41
MODELS = {
    "Logistic Regression": (LogisticRegression(max_iter=500, random_state=SEED), "C", [1, 4]),
    "Multinomial NB": (MultinomialNB(), "alpha", [0.1, 1]),
    "Linear SVM": (LinearSVC(random_state=SEED), "C", [0.5, 2]),
}


def corpus():
    cases = pd.read_csv(ROOT / "data/incidents.tsv", sep="\t")
    probes = pd.read_csv(ROOT / "data/clarify.tsv", sep="\t")
    all_rows = pd.concat([cases, probes], ignore_index=True)
    normalized = all_rows.text.map(normalize)
    if normalized.duplicated().any() or cases.case_id.duplicated().any():
        raise ValueError("Duplicate text or case ID")
    for i, a in enumerate(normalized):
        for j in range(i):
            matcher = SequenceMatcher(None, a, normalized[j])
            if matcher.quick_ratio() >= .85 and matcher.ratio() >= .85:
                raise ValueError(f"Near duplicate cases at {i}, {j}")
    if set(cases.split) != {"train", "validation", "pilot", "test"} or any(
        set(group.label) != set(LABELS) for _, group in cases.groupby("split")
    ):
        raise ValueError("Incomplete labelled splits")
    return cases, probes


def metrics(y, predicted):
    report = classification_report(y, predicted, labels=LABELS, output_dict=True, zero_division=0)
    return {"accuracy": accuracy_score(y, predicted), "classes": report,
            "matrix": confusion_matrix(y, predicted, labels=LABELS).tolist()}


def fit_candidate(name, train):
    estimator, param, values = MODELS[name]
    folds = StratifiedKFold(3, shuffle=True, random_state=SEED)
    pipe = Pipeline([("features", features(True)), ("model", estimator)])
    grid = GridSearchCV(pipe, {"features": [features(False), features(True)],
                                "model__" + param: values}, cv=folds, scoring="f1_macro")
    grid.fit(train.text, train.label)
    model = CalibratedClassifierCV(grid.best_estimator_, cv=folds, method="sigmoid", ensemble=False)
    model.fit(train.text, train.label)
    return model, {"cv_macro_f1": grid.best_score_, param: grid.best_params_["model__" + param],
                   "features": list(dict(grid.best_params_["features"].transformer_list))}


def evaluate(model, rows):
    probabilities = model.predict_proba(rows.text)
    indices = probabilities.argmax(axis=1)
    predicted = model.classes_[indices]
    result = metrics(rows.label, predicted)
    elapsed = []
    for text in list(rows.text) * 3:
        start = perf_counter()
        model.predict_proba([text])
        elapsed.append((perf_counter() - start) * 1000)
    truth = np.array(rows.label)[:, None] == model.classes_
    result.update(log_loss=log_loss(rows.label, probabilities, labels=LABELS),
                  brier=float(np.mean(np.sum((truth - probabilities) ** 2, axis=1))),
                  median_ms=float(np.median(elapsed)), p95_ms=float(np.percentile(elapsed, 95)))
    return result


def selective(model, rows, probes, threshold):
    probs = model.predict_proba(rows.text)
    accepted = probs.max(axis=1) >= threshold
    correct = model.classes_[probs.argmax(axis=1)] == rows.label
    probe_accepted = model.predict_proba(probes.text).max(axis=1) >= threshold
    return {"correct_accepted": int((accepted & correct).sum()),
            "wrong_accepted": int((accepted & ~correct).sum()),
            "abstained": int((~accepted).sum()), "probe_accepted": int(probe_accepted.sum()),
            "probe_total": len(probes)}


def train_release():
    cases, probes = corpus()
    train, val, test = [cases[cases.split == s] for s in ("train", "validation", "test")]
    results, models = {}, {}
    for name in MODELS:
        model, config = fit_candidate(name, train)
        models[name] = model
        results[name] = {**config, **evaluate(model, val)}
    winner = max(results, key=lambda k: (results[k]["classes"]["macro avg"]["f1-score"],
                                       -results[k]["log_loss"]))
    model = models[winner]
    candidates = {}
    for threshold in np.arange(.25, 1, .05).round(2):
        stats = selective(model, val, probes[probes.split == "validation"], threshold)
        candidates[threshold] = stats
    # Conservative operating point: first minimize validation probe admissions,
    # then maximize correct suggestions minus three times erroneous suggestions.
    def utility(t):
        s = candidates[t]
        return -s["probe_accepted"], s["correct_accepted"] - 3 * s["wrong_accepted"], t
    threshold = max(candidates, key=utility)
    heldout = evaluate(model, test)
    report = {"seed": SEED, "dataset_version": "prototype-1", "winner": winner,
              "labels": LABELS, "validation": results, "test": heldout,
              "threshold": threshold, "validation_threshold_grid": candidates,
              "test_selective": selective(model, test, probes[probes.split == "test"], threshold)}
    output = ROOT / "evaluation"
    output.mkdir(exist_ok=True)
    (output / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    fig, (ax, matrix) = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    ax.barh(list(results), [r["classes"]["macro avg"]["f1-score"] for r in results.values()])
    ax.set(xlim=(0, 1), xlabel="Validation macro-F1")
    matrix.imshow(heldout["matrix"], cmap="Blues")
    matrix.set(xticks=range(8), yticks=range(8), xticklabels=LABELS, yticklabels=LABELS,
               xlabel="Predicted", ylabel="Actual", title="Selected model · independent test")
    matrix.tick_params(axis="x", labelrotation=75)
    for i, row in enumerate(heldout["matrix"]):
        for j, n in enumerate(row):
            matrix.text(j, i, n, ha="center", va="center", color="white" if n >= 3 else "black")
    fig.savefig(output / "comparison.png", dpi=140)
    plt.close(fig)
    RELEASE.mkdir(exist_ok=True)
    path = RELEASE / "pipeline.joblib"
    joblib.dump(model, path, compress=3)
    metadata = {k: report[k] for k in ("labels", "winner", "dataset_version", "seed", "threshold")}
    metadata.update(model_version="prototype-1", packages={k: version(k) for k in RUNTIME_PACKAGES},
                    sha256=sha256(path.read_bytes()).hexdigest(),
                    data_sha256={p.name: sha256(p.read_bytes()).hexdigest() for p in (ROOT / "data").glob("*.tsv")},
                    training_config={key: results[winner][key] for key in
                                     ("features", MODELS[winner][1], "cv_macro_f1")},
                    calibration="3-fold out-of-fold sigmoid, ensemble=False",
                    evaluation="ml/evaluation/metrics.json")
    (RELEASE / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(winner, "threshold", threshold, "test macro-F1", heldout["classes"]["macro avg"]["f1-score"])


if __name__ == "__main__":
    train_release()
