"""Phase 4.2 training, gate tuning, calibration, and frozen evaluation."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import sqrt
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, log_loss
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from app.ml.classifier import FAMILY, LABELS, TrainedDetector, load_detector
from app.ml.features import features
from ml.phase41.experiment import counts, promotion
from ml.phase41.optimization.data import PREVIOUS
from ml.phase41.optimization.run import apply, scores, verified
from ml.train import SEED, evaluate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FOLDS = StratifiedKFold(3, shuffle=True, random_state=SEED)

CANDIDATE_GRIDS = {
    "Logistic Regression": (
        LogisticRegression(max_iter=1000, random_state=SEED),
        {"model__C": [0.5, 1, 2, 4], "model__class_weight": [None, "balanced"]},
    ),
    "Multinomial NB": (
        MultinomialNB(),
        {"model__alpha": [0.05, 0.1, 0.25, 0.5, 1.0]},
    ),
    "Linear SVM": (
        LinearSVC(random_state=SEED, max_iter=2000),
        {"model__C": [0.25, 0.5, 1, 2], "model__class_weight": [None, "balanced"]},
    ),
}


def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def corpus():
    path = ROOT / "partitions.tsv"
    if sha256(path.read_bytes()).hexdigest() != json.loads((ROOT / "manifest.json").read_text())["sha256"]:
        raise ValueError("Dataset integrity check failed")
    return pd.read_csv(path, sep="\t")


def feature_variants():
    return {
        "word": features(False),
        "char": FeatureUnion([features(True).transformer_list[1]]),
        "word+char": features(True),
    }


def tune_gate(train, val):
    y_train = (train.label != "clarify").to_numpy()
    y_val = (val.label != "clarify").to_numpy()
    variants = feature_variants()
    best_gate = None
    best_score = None
    trials = []
    for fname, vec in variants.items():
        for c_val in (0.5, 1.0, 2.0, 4.0):
            for cw in (None, "balanced"):
                pipe = Pipeline([
                    ("features", clone(vec)),
                    ("gate", LogisticRegression(C=c_val, class_weight=cw, random_state=SEED, max_iter=1000)),
                ])
                pipe.fit(train.text, y_train)
                probs = pipe.predict_proba(val.text)[:, 1]
                preds = probs >= 0.5
                f1 = float(f1_score(y_val, preds))
                loss = float(log_loss(y_val, probs))
                score = (round(f1, 4), -loss)
                trials.append({"features": fname, "C": c_val, "class_weight": cw, "val_f1": f1, "val_log_loss": loss})
                if best_score is None or score > best_score:
                    best_score = score
                    best_gate = (pipe, trials[-1])
    return best_gate[0], best_gate[1], trials


def train_one(name, positive, validation):
    estimator, param_grid = CANDIDATE_GRIDS[name]
    variants = feature_variants()
    pipe = Pipeline([("features", variants["word"]), ("model", clone(estimator))])
    grid_params = {"features": list(variants.values()), **param_grid}
    search = GridSearchCV(pipe, grid_params, cv=FOLDS, scoring="f1_macro")
    search.fit(positive.text, positive.label)

    trials = []
    for cfg, mean in zip(search.cv_results_["params"], search.cv_results_["mean_test_score"]):
        entry = {"features": next(k for k, v in variants.items() if v is cfg["features"]), "cv_macro_f1": float(mean)}
        for k, v in cfg.items():
            if k != "features":
                entry[k.replace("model__", "")] = v
        trials.append(entry)

    models, losses = {}, {}
    for ensemble in (False, True):
        key = "fold_ensemble" if ensemble else "refit"
        estimator_cal = CalibratedClassifierCV(search.best_estimator_, cv=FOLDS, method="sigmoid", ensemble=ensemble)
        models[key] = estimator_cal.fit(positive.text, positive.label)
        losses[key] = float(log_loss(validation.label, estimator_cal.predict_proba(validation.text), labels=LABELS))
    method = min(losses, key=losses.get)
    return models[method], dict(
        trials=trials,
        chosen=trials[search.best_index_],
        calibration=method,
        validation_log_losses=losses,
    )


def choose_thresholds(val, values):
    grid = []
    for f in np.arange(0.35, 0.96, 0.05).round(2):
        for s in np.arange(0.35, 0.96, 0.05).round(2):
            result = counts(val, apply(values, f, s))
            grid.append(dict(family=float(f), scope=float(s), **result))
    errors = min(x["wrong"] + x["false_accept"] for x in grid)
    safe = [x for x in grid if x["wrong"] + x["false_accept"] == errors]
    best = max(x["correct"] for x in safe)
    n = safe[0]["incidents"]
    tolerance = sqrt(best * (1 - best / n)) if n > 0 else 0
    contenders = [x for x in safe if x["correct"] >= best - tolerance]
    # Within zero-error contenders (within 1 SE of best coverage), prefer headroom at both thresholds.
    chosen = max(contenders, key=lambda x: (min(x["scope"], x["family"]), x["scope"] + x["family"], x["correct"]))
    return chosen, grid


def fit():
    data = corpus()
    train = data[data.split == "train"]
    val = data[data.split == "validation"]
    pos = train[train.label != "clarify"]
    labeled_val = val[val.label != "clarify"]

    gate, gate_cfg, gate_trials = tune_gate(train, val)
    results, fitted = {}, {}
    for name in CANDIDATE_GRIDS:
        model, config = train_one(name, pos, labeled_val)
        fitted[name] = model
        chosen, grid = choose_thresholds(val, scores(model, gate, val))
        results[name] = dict(config=config, chosen=chosen, validation=evaluate(model, labeled_val))

    def ranking(name):
        v = results[name]
        return (
            -v["chosen"]["wrong"] - v["chosen"]["false_accept"],
            v["chosen"]["correct"],
            v["validation"]["classes"]["macro avg"]["f1-score"],
            -v["validation"]["log_loss"],
        )

    winner = max(results, key=ranking)
    OUT.mkdir(exist_ok=True)
    path = OUT / "candidate.joblib"
    joblib.dump({"model": fitted[winner], "gate": gate}, path, compress=3)
    selected = results[winner]["chosen"]
    freeze = dict(
        winner=winner,
        family=selected["family"],
        scope=selected["scope"],
        seed=SEED,
        gate_config=gate_cfg,
        gate_trials=gate_trials,
        dataset=json.loads((ROOT / "manifest.json").read_text())["sha256"],
        sha256=sha256(path.read_bytes()).hexdigest(),
        candidates=results,
    )
    write("selection.json", freeze)
    print(f"Winner: {winner} | Gate: {gate_cfg['features']} C={gate_cfg['C']} cw={gate_cfg['class_weight']} | Operating point: {selected}")


def run_final():
    data = corpus()
    freeze = json.loads((OUT / "selection.json").read_text())
    assert freeze["dataset"] == json.loads((ROOT / "manifest.json").read_text())["sha256"]
    new_bundle = verified(OUT / "candidate.joblib", freeze["sha256"])
    old_detector = load_detector()
    if not isinstance(old_detector, TrainedDetector):
        raise ValueError("Deployed baseline unavailable")

    archived = pd.read_csv(PREVIOUS / "prepared.tsv", sep="\t")
    sources = [
        ("prototype-1", old_detector.model, None, old_detector.threshold, 0.0),
        ("phase42", new_bundle["model"], new_bundle["gate"], freeze["family"], freeze["scope"]),
    ]
    result, mistakes = {}, []
    test = data[data.split == "test"]
    external = data[data.split == "external"]
    for name, model, gate, f, s in sources:
        metrics = evaluate(model, test[test.label != "clarify"])
        for split, rows in [
            ("decisions", test),
            ("external", external),
            ("old_test", archived[archived.split == "test"]),
            ("old_external", archived[archived.split == "external"]),
        ]:
            values = scores(model, gate, rows)
            predicted = apply(values, f, s)
            metrics[split] = counts(rows, predicted)
            for row, code, prob, scope in zip(rows.itertuples(), predicted, values[1], values[2]):
                if code is not None and row.label != code:
                    mistakes.append(dict(
                        model=name, panel=split, case_id=row.case_id,
                        actual=row.label, prediction=code, family_score=prob, scope_score=scope,
                    ))
        result[name] = metrics

    old_m, new_m = result["prototype-1"], result["phase42"]
    verdict = promotion(old_m, new_m, old_m["external"], new_m["external"])
    write("final.json", dict(
        checks=verdict,
        eligible=all(verdict.values()),
        labels=LABELS,
        metrics=result,
        selection_sha256=sha256((OUT / "selection.json").read_bytes()).hexdigest(),
    ))
    pd.DataFrame(mistakes).to_csv(OUT / "accepted_errors.tsv", sep="\t", index=False)

    # Render confusion matrix & model comparison chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    models_list = list(freeze["candidates"].keys())
    f1s = [freeze["candidates"][m]["validation"]["classes"]["macro avg"]["f1-score"] for m in models_list]
    ax1.barh(models_list, f1s, color=["#64748b" if m != freeze["winner"] else "#0f766e" for m in models_list])
    ax1.set(xlim=(0, 1), xlabel="Validation Macro-F1", title="Phase 4.2 Candidate Validation Macro-F1")
    for idx, val_f1 in enumerate(f1s):
        ax1.text(val_f1 + 0.01, idx, f"{val_f1:.3f}", va="center")

    mat = np.array(new_m["matrix"])
    ax2.imshow(mat, cmap="Blues")
    ax2.set(xticks=range(8), yticks=range(8), xticklabels=LABELS, yticklabels=LABELS,
            xlabel="Predicted", ylabel="Actual", title=f"Phase 4.2 ({freeze['winner']}) · Test Confusion Matrix")
    ax2.tick_params(axis="x", labelrotation=75)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax2.text(j, i, str(mat[i, j]), ha="center", va="center", color="white" if mat[i, j] >= 4 else "black")
    fig.savefig(OUT / "comparison.png", dpi=140)
    plt.close(fig)

    print("Acceptance checks:", verdict)
    print("Eligible:", all(verdict.values()))
    print("prototype-1 local:", old_m["decisions"], "ext:", old_m["external"])
    print("phase42     local:", new_m["decisions"], "ext:", new_m["external"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fit", "evaluate"])
    if parser.parse_args().stage == "fit":
        fit()
    else:
        run_final()
