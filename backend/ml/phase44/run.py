"""Phase 4.4 capacity experiments (100K, 250K, 500K) on external CFPB/CLINC + multilingual corpus."""
import argparse
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
from time import perf_counter

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss, precision_recall_fscore_support
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from app.ml.classifier import LABELS, TrainedDetector
from app.ml.features import normalize
from ml.phase41.experiment import counts, promotion
from ml.phase41.optimization.run import apply, scores, verified
from ml.train import SEED, evaluate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
FOLDS = StratifiedKFold(3, shuffle=True, random_state=SEED)
ROLLBACK_P2 = ROOT.parent / "phase42" / "rollback" / "prototype-2"

TIERS = {
    "tier_100k": {"word_ngram": (1, 2), "char_ngram": (3, 5), "word_max": 3500, "char_max": 9000},
    "tier_250k": {"word_ngram": (1, 3), "char_ngram": (2, 5), "word_max": 8000, "char_max": 22000},
    "tier_500k": {"word_ngram": (1, 3), "char_ngram": (2, 6), "word_max": 15000, "char_max": 45000},
}

CANDIDATE_GRIDS = {
    "Multinomial NB": (
        MultinomialNB(),
        {"model__alpha": [0.05, 0.1, 0.25, 0.5]},
    ),
    "Logistic Regression": (
        LogisticRegression(max_iter=1000, random_state=SEED),
        {"model__C": [0.5, 1.0, 2.0, 4.0], "model__class_weight": [None, "balanced"]},
    ),
    "Linear SVM": (
        LinearSVC(random_state=SEED, max_iter=2000),
        {"model__C": [0.25, 0.5, 1.0, 2.0], "model__class_weight": [None, "balanced"]},
    ),
}


def write(name, data):
    (OUT / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def corpus():
    path = ROOT / "partitions.tsv"
    if sha256(path.read_bytes()).hexdigest() != json.loads((ROOT / "manifest.json").read_text())["sha256"]:
        raise ValueError("Dataset integrity check failed")
    return pd.read_csv(path, sep="\t")


def build_features(tier_cfg, mode: str) -> FeatureUnion:
    parts = []
    if mode in ("word", "word+char"):
        parts.append((
            "words",
            TfidfVectorizer(
                preprocessor=normalize,
                ngram_range=tier_cfg["word_ngram"],
                token_pattern=r"(?u)\b\w+(?:'\w+)?\b",
                sublinear_tf=True,
                max_features=tier_cfg["word_max"],
            ),
        ))
    if mode in ("char", "word+char"):
        parts.append((
            "characters",
            TfidfVectorizer(
                preprocessor=normalize,
                analyzer="char_wb",
                ngram_range=tier_cfg["char_ngram"],
                sublinear_tf=True,
                max_features=tier_cfg["char_max"],
            ),
        ))
    return FeatureUnion(parts)


def inspect_params(model, gate) -> dict:
    cc = model.calibrated_classifiers_[0]
    pipe = cc.estimator
    feat = pipe.named_steps["features"]
    m_vocab = {name: len(vec.vocabulary_) for name, vec in feat.transformer_list}
    clf = pipe.named_steps["model"]
    if hasattr(clf, "feature_log_prob_"):
        m_weights = int(clf.feature_log_prob_.size)
        m_intercepts = int(clf.class_log_prior_.size)
    else:
        m_weights = int(clf.coef_.size)
        m_intercepts = int(clf.intercept_.size)
    m_cal = sum(2 for _ in cc.calibrators)

    g_feat = gate.named_steps["features"]
    g_vocab = {name: len(vec.vocabulary_) for name, vec in g_feat.transformer_list}
    g_clf = gate.named_steps["gate"]
    g_weights = int(g_clf.coef_.size)
    g_intercepts = int(g_clf.intercept_.size)

    return {
        "model_word_vocab": m_vocab.get("words", 0),
        "model_char_vocab": m_vocab.get("characters", 0),
        "model_input_features": sum(m_vocab.values()),
        "model_weights": m_weights,
        "model_intercepts": m_intercepts,
        "model_calibration_params": m_cal,
        "model_total_params": m_weights + m_intercepts + m_cal,
        "gate_word_vocab": g_vocab.get("words", 0),
        "gate_char_vocab": g_vocab.get("characters", 0),
        "gate_input_features": sum(g_vocab.values()),
        "gate_weights": g_weights,
        "gate_intercepts": g_intercepts,
        "gate_total_params": g_weights + g_intercepts,
        "total_trainable_params": m_weights + m_intercepts + m_cal + g_weights + g_intercepts,
    }


def tune_gate(train, val, tier_cfg):
    y_train = (train.label != "clarify").to_numpy()
    y_val = (val.label != "clarify").to_numpy()
    best_gate = None
    best_score = None
    for mode in ("word", "char", "word+char"):
        vec = build_features(tier_cfg, mode)
        for c_val in (0.5, 1.0, 2.0, 4.0):
            for cw in (None, "balanced"):
                pipe = Pipeline([
                    ("features", clone(vec)),
                    ("gate", LogisticRegression(C=c_val, class_weight=cw, random_state=SEED, max_iter=1000)),
                ])
                pipe.fit(train.text, y_train)
                probs = pipe.predict_proba(val.text)[:, 1]
                f1 = float(f1_score(y_val, probs >= 0.5))
                loss = float(log_loss(y_val, probs))
                score = (round(f1, 4), -loss)
                if best_score is None or score > best_score:
                    best_score = score
                    best_gate = (pipe, {"features": mode, "C": c_val, "class_weight": cw, "val_f1": f1, "val_log_loss": loss})
    return best_gate


def train_one(name, positive, validation, tier_cfg):
    estimator, param_grid = CANDIDATE_GRIDS[name]
    variants = {m: build_features(tier_cfg, m) for m in ("word", "char", "word+char")}
    pipe = Pipeline([("features", variants["word"]), ("model", clone(estimator))])
    search = GridSearchCV(pipe, {"features": list(variants.values()), **param_grid}, cv=FOLDS, scoring="f1_macro")
    search.fit(positive.text, positive.label)

    best_cfg = search.best_params_
    chosen_mode = next(k for k, v in variants.items() if v is best_cfg["features"])
    chosen = {"features": chosen_mode, "cv_macro_f1": float(search.best_score_)}
    for k, v in best_cfg.items():
        if k != "features":
            chosen[k.replace("model__", "")] = v

    models, losses = {}, {}
    for ensemble in (False, True):
        key = "fold_ensemble" if ensemble else "refit"
        cal = CalibratedClassifierCV(search.best_estimator_, cv=FOLDS, method="sigmoid", ensemble=ensemble)
        models[key] = cal.fit(positive.text, positive.label)
        losses[key] = float(log_loss(validation.label, cal.predict_proba(validation.text), labels=LABELS))
    method = min(losses, key=losses.get)
    return models[method], {"chosen": chosen, "calibration": method, "validation_log_losses": losses}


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
    return max(contenders, key=lambda x: (min(x["scope"], x["family"]), x["scope"] + x["family"], x["correct"]))


def by_language(model, gate, test, fam_t, scope_t):
    out = {}
    for lang in ("en", "ta", "tanglish"):
        sub = test[test.language == lang]
        inc = sub[sub.label != "clarify"]
        probs = model.predict_proba(inc.text)
        preds = model.classes_[probs.argmax(axis=1)]
        p, r, f1, _ = precision_recall_fscore_support(inc.label, preds, labels=list(LABELS), average="macro", zero_division=0)
        dec = counts(sub, apply(scores(model, gate, sub), fam_t, scope_t))
        out[lang] = {
            "accuracy": float(accuracy_score(inc.label, preds)),
            "macro_f1": float(f1),
            "median_top_prob": float(np.median(probs.max(axis=1))),
            "decisions": dec,
        }
    return out


def fit():
    data = corpus()
    train = data[data.split == "train"]
    val = data[data.split == "validation"]
    pos = train[train.label != "clarify"]
    labeled_val = val[val.label != "clarify"]

    OUT.mkdir(exist_ok=True)
    tier_summaries = {}
    best_overall = None

    for tier_name, tier_cfg in TIERS.items():
        t_start = perf_counter()
        gate, gate_cfg = tune_gate(train, val, tier_cfg)
        candidates = {}
        fitted = {}
        for name in CANDIDATE_GRIDS:
            m_start = perf_counter()
            model, config = train_one(name, pos, labeled_val, tier_cfg)
            m_dur = perf_counter() - m_start
            fitted[name] = model
            chosen = choose_thresholds(val, scores(model, gate, val))
            val_eval = evaluate(model, labeled_val)
            p_counts = inspect_params(model, gate)
            candidates[name] = {
                "config": config,
                "chosen": chosen,
                "validation": val_eval,
                "params": p_counts,
                "train_seconds": round(m_dur, 3),
            }

        def ranking(name):
            v = candidates[name]
            return (
                -v["chosen"]["wrong"] - v["chosen"]["false_accept"],
                v["chosen"]["correct"],
                v["validation"]["classes"]["macro avg"]["f1-score"],
                -v["validation"]["log_loss"],
            )

        tier_winner = max(candidates, key=ranking)
        tier_dur = perf_counter() - t_start
        bundle_path = OUT / f"{tier_name}.joblib"
        joblib.dump({"model": fitted[tier_winner], "gate": gate}, bundle_path, compress=3)
        bundle_bytes = bundle_path.stat().st_size

        tier_summaries[tier_name] = {
            "winner": tier_winner,
            "gate_config": gate_cfg,
            "tier_train_seconds": round(tier_dur, 3),
            "artifact_bytes": bundle_bytes,
            "artifact_mb": round(bundle_bytes / 1e6, 4),
            "sha256": sha256(bundle_path.read_bytes()).hexdigest(),
            "candidates": candidates,
        }
        print(
            f"[{tier_name}] winner={tier_winner} params={candidates[tier_winner]['params']['total_trainable_params']:,} "
            f"val_f1={candidates[tier_winner]['validation']['classes']['macro avg']['f1-score']:.4f} "
            f"val_op={candidates[tier_winner]['chosen']} size={bundle_bytes/1e6:.3f}MB time={tier_dur:.2f}s"
        )

        w_rank = ranking(tier_winner)
        if best_overall is None or w_rank > best_overall[0]:
            best_overall = (w_rank, tier_name, tier_winner)

    sel_tier = best_overall[1]
    sel_name = best_overall[2]
    freeze = {
        "selected_tier": sel_tier,
        "winner": sel_name,
        "family": tier_summaries[sel_tier]["candidates"][sel_name]["chosen"]["family"],
        "scope": tier_summaries[sel_tier]["candidates"][sel_name]["chosen"]["scope"],
        "seed": SEED,
        "dataset": json.loads((ROOT / "manifest.json").read_text())["sha256"],
        "sha256": tier_summaries[sel_tier]["sha256"],
        "tiers": tier_summaries,
    }
    write("selection.json", freeze)
    print(f"\nOverall validation winner: {sel_tier} / {sel_name} (family={freeze['family']}, scope={freeze['scope']})")


def run_final():
    data = corpus()
    freeze = json.loads((OUT / "selection.json").read_text())
    assert freeze["dataset"] == json.loads((ROOT / "manifest.json").read_text())["sha256"]

    p2_meta = json.loads((ROLLBACK_P2 / "manifest.json").read_text())
    p2_bundle = verified(ROLLBACK_P2 / "pipeline.joblib", p2_meta["sha256"])
    incumbent = TrainedDetector(p2_bundle["model"], p2_meta["threshold"], gate=p2_bundle["gate"], scope_threshold=p2_meta["scope_threshold"])

    test = data[data.split == "test"]
    external = data[data.split == "external"]
    labeled_test = test[test.label != "clarify"]

    inc_metrics = evaluate(incumbent.model, labeled_test)
    inc_metrics["decisions"] = counts(test, apply(scores(incumbent.model, incumbent.gate, test), incumbent.threshold, incumbent.scope_threshold))
    inc_metrics["external"] = counts(external, apply(scores(incumbent.model, incumbent.gate, external), incumbent.threshold, incumbent.scope_threshold))
    inc_metrics["by_language"] = by_language(incumbent.model, incumbent.gate, test, incumbent.threshold, incumbent.scope_threshold)
    inc_metrics["params"] = inspect_params(incumbent.model, incumbent.gate)

    tier_results = {}
    for tier_name, tdata in freeze["tiers"].items():
        bundle = verified(OUT / f"{tier_name}.joblib", tdata["sha256"])
        w_name = tdata["winner"]
        op = tdata["candidates"][w_name]["chosen"]
        m = evaluate(bundle["model"], labeled_test)
        m["decisions"] = counts(test, apply(scores(bundle["model"], bundle["gate"], test), op["family"], op["scope"]))
        m["external"] = counts(external, apply(scores(bundle["model"], bundle["gate"], external), op["family"], op["scope"]))
        m["by_language"] = by_language(bundle["model"], bundle["gate"], test, op["family"], op["scope"])
        m["params"] = tdata["candidates"][w_name]["params"]
        m["artifact_mb"] = tdata["artifact_mb"]
        m["train_seconds"] = tdata["tier_train_seconds"]
        m["checks"] = promotion(inc_metrics, m, inc_metrics["external"], m["external"])
        m["eligible"] = all(m["checks"].values())
        tier_results[tier_name] = m
        print(
            f"Eval {tier_name:10s} | params={m['params']['total_trainable_params']:>8,} | "
            f"F1={m['classes']['macro avg']['f1-score']:.4f} | "
            f"local={m['decisions']['correct']}/48 err={m['decisions']['wrong']+m['decisions']['false_accept']} | "
            f"ext={m['external']['correct']}/96 err={m['external']['wrong']+m['external']['false_accept']} | "
            f"ta={m['by_language']['ta']['decisions']['correct']}/16 | "
            f"eligible={m['eligible']} checks={m['checks']}"
        )

    sel_tier = freeze["selected_tier"]
    final_data = {
        "selected_tier": sel_tier,
        "winner": freeze["winner"],
        "eligible": tier_results[sel_tier]["eligible"],
        "checks": tier_results[sel_tier]["checks"],
        "labels": LABELS,
        "incumbent_prototype2": inc_metrics,
        "tiers": tier_results,
        "selection_sha256": sha256((OUT / "selection.json").read_bytes()).hexdigest(),
    }
    write("final.json", final_data)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5), layout="constrained")
    names = ["prototype-2 (83K)"] + [f"{t} ({tier_results[t]['params']['total_trainable_params']//1000}K)" for t in TIERS]
    f1s = [inc_metrics["classes"]["macro avg"]["f1-score"]] + [tier_results[t]["classes"]["macro avg"]["f1-score"] for t in TIERS]
    ax1.barh(names, f1s, color=["#64748b"] + ["#0f766e" if tier_results[t]["eligible"] else "#b45309" for t in TIERS])
    ax1.set(xlim=(0, 1), xlabel="Test Macro-F1", title="Phase 4.4 · Macro-F1 vs prototype-2")
    for idx, v in enumerate(f1s):
        ax1.text(v + 0.01, idx, f"{v:.3f}", va="center")

    mat = np.array(tier_results[sel_tier]["matrix"])
    ax2.imshow(mat, cmap="Blues")
    ax2.set(xticks=range(8), yticks=range(8), xticklabels=LABELS, yticklabels=LABELS,
            xlabel="Predicted", ylabel="Actual", title=f"Selected ({sel_tier}) · Test Confusion Matrix")
    ax2.tick_params(axis="x", labelrotation=75)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax2.text(j, i, str(mat[i, j]), ha="center", va="center", color="white" if mat[i, j] >= 4 else "black")
    fig.savefig(OUT / "comparison.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["fit", "evaluate"])
    if parser.parse_args().stage == "fit":
        fit()
    else:
        run_final()
