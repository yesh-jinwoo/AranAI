from hashlib import sha256
import json

import numpy as np

from app.ml.classifier import RELEASE
from ml.phase41.experiment import promotion
from ml.phase41.prepare import ROOT as P41_ROOT
from ml.phase41.optimization.data import Overlap
from ml.phase41.optimization.run import OUT, apply, corpus


def test_external_is_exclusively_fresh_and_development_only_sources_stay_separate():
    rows = corpus()
    assert rows.case_id.is_unique
    assert set(rows[rows.split == "external"].source) == {"bank-fresh"}
    assert set(rows[rows.split == "test"].source) == {"fresh"}
    assert len(rows.query("split == 'test' and label != 'clarify'").groupby("label")) == 8
    assert not set(rows.query("split == 'external'").text) & set(rows.query("split != 'external'").text)


def test_overlap_blocks_reordered_and_lexically_similar_reports():
    seen = Overlap(["my bank card delivery is delayed"])
    assert seen.contains("Delayed is my bank card delivery!")
    assert seen.contains("my bank card delivery is delayd")
    assert not seen.contains("I see unknown withdrawals")


def test_scope_and_family_thresholds_are_independent_and_inclusive():
    values = np.array(["other"] * 3), np.array([.59, .60, .91]), np.array([.91, .70, .69])
    assert list(apply(values, .60, .70)) == [None, "other", None]


def test_release_selection_and_original_acceptance_contract():
    result = json.loads((OUT / "final.json").read_text())
    freeze = json.loads((OUT / "selection.json").read_text())
    assert sha256((OUT / "candidate.joblib").read_bytes()).hexdigest() == freeze["sha256"]
    assert sha256((OUT / "selection.json").read_bytes()).hexdigest() == result["selection_sha256"]
    rollback = P41_ROOT / "rollback" / "prototype-1" / "pipeline.joblib"
    assert sha256(rollback.read_bytes()).hexdigest() == "69c8398b7094b3bb71a83745e8d1ba9f60e8d9275a96067fd15b212b7d5900c5"
    base, new = result["metrics"]["prototype-1"], result["metrics"]["optimized"]
    assert result["checks"] == promotion(base, new, base["external"], new["external"])
    assert result["eligible"] == all(result["checks"].values())
