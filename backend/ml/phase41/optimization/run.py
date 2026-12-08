"""Two separate commands: fit freezes selection; evaluate uses it unchanged."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from math import sqrt

import joblib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import log_loss
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from app.ml.classifier import FAMILY, LABELS, TrainedDetector, load_detector
from app.ml.features import features
from ml.train import MODELS, SEED, evaluate
from ml.phase41.experiment import OUT as PREVIOUS_RUN, counts, promotion, train_gate
from ml.phase41.optimization.data import ROOT, PREVIOUS

OUT = ROOT / "results"
FOLDS = StratifiedKFold(3, shuffle=True, random_state=SEED)


def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def corpus():
    path = ROOT / "partitions.tsv"
    if sha256(path.read_bytes()).hexdigest() != json.loads((ROOT / "manifest.json").read_text())["sha256"]:
        raise ValueError("Dataset integrity check failed")
    return pd.read_csv(path, sep="\t")


def verified(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError("Candidate checksum mismatch")
    return joblib.load(BytesIO(data))


def previous():
    entry = json.loads((PREVIOUS_RUN / "comparison.json").read_text())["candidates"]["Linear SVM"]
    return verified(PREVIOUS_RUN / entry["artifact"], entry["sha256"])


def scores(model, gate, rows):
    # Preserve rule conflicts, subtypes and the explicit UPI branch in the old detector.
    detector = TrainedDetector(model, 0)
    top = model.predict_proba(rows.text).max(axis=1)
    scope = gate.predict_proba(rows.text)[:, list(gate.classes_).index(True)] if gate is not None else np.ones(len(rows))
    codes = []
    for i, text in enumerate(rows.text):
        result = detector.detect(text)
        code = result.candidates[0] if len(result.candidates) == 1 else None
        codes.append(FAMILY.get(code, code))
        if code and result.method == "deterministic_rules":
            top[i] = 1.
    return np.array(codes, dtype=object), top, scope


def apply(values, family_min, scope_min):
    codes, family, scope = values
    return np.where((family >= family_min) & (scope >= scope_min), codes, None)


def choose_thresholds(val, values):
    grid = []
    for f in np.arange(.35, 1., .05).round(2):
        for s in np.arange(.45, 1., .05).round(2):
            result = counts(val, apply(values, f, s))
            grid.append(dict(family=f, scope=s, **result))
    # Minimize validation errors. Among comparable coverage settings, prefer
    # thresholds with headroom, rather than fitting to one borderline example.
    errors = min(x["wrong"] + x["false_accept"] for x in grid)
    safe = [x for x in grid if x["wrong"] + x["false_accept"] == errors]
    best = max(x["correct"] for x in safe)
    n = safe[0]["incidents"]
    tolerance = sqrt(best * (1 - best/n))
    contenders = [x for x in safe if x["correct"] >= best - tolerance]
    return max(contenders, key=lambda x: (min(x["scope"], x["family"]), x["scope"]+x["family"], x["correct"])), grid


def train_one(name, positive, validation):
    model, param, choices = MODELS[name]
    variants = {"word": features(False), "char": FeatureUnion([features(True).transformer_list[1]]),
                "word+char": features(True)}
    pipe = Pipeline([("features", variants["word"]), ("model", clone(model))])
    search = GridSearchCV(pipe, {"features": list(variants.values()), "model__"+param: choices},
                          cv=FOLDS, scoring="f1_macro")
    search.fit(positive.text, positive.label)
    trials = []
    for cfg, mean in zip(search.cv_results_["params"], search.cv_results_["mean_test_score"]):
        trials.append({"features": next(k for k,v in variants.items() if v is cfg["features"]),
                       param: cfg["model__"+param], "cv_macro_f1": mean})
    models, losses = {}, {}
    for ensemble in (False, True):
        key = "fold_ensemble" if ensemble else "refit"
        estimator = CalibratedClassifierCV(search.best_estimator_, cv=FOLDS, method="sigmoid", ensemble=ensemble)
        models[key] = estimator.fit(positive.text, positive.label)
        losses[key] = float(log_loss(validation.label, estimator.predict_proba(validation.text), labels=LABELS))
    method = min(losses, key=losses.get)
    return models[method], dict(trials=trials, chosen=trials[search.best_index_],
                                calibration=method, validation_log_losses=losses)


def fit():
    data = corpus()
    train = data[data.split == "train"]
    val = data[data.split == "validation"]
    pos = train[train.label != "clarify"]
    labeled_val = val[val.label != "clarify"]
    gate = train_gate(train)
    results, fitted = {}, {}
    for name in MODELS:
        model, config = train_one(name, pos, labeled_val)
        fitted[name] = model
        chosen, grid = choose_thresholds(val, scores(model, gate, val))
        results[name] = dict(config=config, chosen=chosen, grid=grid, validation=evaluate(model, labeled_val))
    def ranking(name):
        v = results[name]
        return (-v["chosen"]["wrong"]-v["chosen"]["false_accept"],
                v["validation"]["classes"]["macro avg"]["f1-score"], v["chosen"]["correct"])
    winner = max(results, key=ranking)
    OUT.mkdir(exist_ok=True)
    path = OUT / "candidate.joblib"
    joblib.dump({"model":fitted[winner], "gate":gate}, path, compress=3)
    selected = results[winner]["chosen"]
    freeze = dict(winner=winner, family=selected["family"], scope=selected["scope"], seed=SEED,
                  dataset=json.loads((ROOT/"manifest.json").read_text())["sha256"],
                  sha256=sha256(path.read_bytes()).hexdigest(), candidates=results)
    write("selection.json", freeze)
    print(winner, "validation operating point", selected)


def run_final():
    data = corpus()
    freeze = json.loads((OUT/"selection.json").read_text())
    assert freeze["dataset"] == json.loads((ROOT/"manifest.json").read_text())["sha256"]
    new = verified(OUT/"candidate.joblib", freeze["sha256"])
    old = load_detector()
    if not isinstance(old, TrainedDetector):
        raise ValueError("Deployed baseline unavailable")
    prior = previous()
    sources = [("prototype-1", old.model, None, old.threshold, 0),
               ("previous-svm",prior["model"],prior["gate"],.55,.5),
               ("optimized",new["model"],new["gate"],freeze["family"],freeze["scope"])]
    archived = pd.read_csv(PREVIOUS / "prepared.tsv", sep="\t")
    result, mistakes = {}, []
    for name, model, gate, f, s in sources:
        test = data[data.split=="test"]
        metrics = evaluate(model, test[test.label!="clarify"])
        for split, rows in [("decisions",test),("external",data[data.split=="external"]),
                            ("old_test",archived[archived.split=="test"]),("old_external",archived[archived.split=="external"])]:
            values = scores(model, gate, rows)
            predicted = apply(values, f, s)
            metrics[split] = counts(rows,predicted)
            for row, code, prob, scope in zip(rows.itertuples(),predicted,values[1],values[2]):
                if code is not None and row.label != code:
                    mistakes.append(dict(model=name, panel=split, case_id=row.case_id, actual=row.label,
                                         prediction=code, family_score=prob, scope_score=scope))
        result[name] = metrics
    old, new = result["prototype-1"], result["optimized"]
    verdict = promotion(old, new, old["external"], new["external"])
    write("final.json", dict(checks=verdict, eligible=all(verdict.values()), labels=LABELS, metrics=result,
                             selection_sha256=sha256((OUT/"selection.json").read_bytes()).hexdigest()))
    pd.DataFrame(mistakes).to_csv(OUT/"accepted_errors.tsv", sep="\t", index=False)
    print(verdict)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fit","evaluate"])
    if parser.parse_args().stage == "fit":
        fit()
    else:
        run_final()
