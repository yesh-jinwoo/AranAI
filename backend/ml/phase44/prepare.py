"""Build Phase 4.4 corpus from acquired external datasets + multilingual cases; keep test & external frozen."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from app.agent.privacy import sanitize
from ml.phase41.optimization.data import COLUMNS, Overlap
from ml.phase41.prepare import PII
from ml.phase42.data import ROOT as P42_ROOT

ROOT = Path(__file__).resolve().parent

# Cap per (source, label) in train/val so CFPB & CLINC enrich without overwhelming minority classes
TRAIN_CAPS = {
    ("milesbutler/consumer_complaints", "financial_fraud"): 160,
    ("milesbutler/consumer_complaints", "identity_theft"): 120,
    ("milesbutler/consumer_complaints", "phishing"): 60,
    ("milesbutler/consumer_complaints", "clarify"): 160,
    ("clinc/oos-eval", "clarify"): 450,
}
VAL_CAPS = {
    ("milesbutler/consumer_complaints", "financial_fraud"): 30,
    ("milesbutler/consumer_complaints", "identity_theft"): 25,
    ("milesbutler/consumer_complaints", "phishing"): 12,
    ("milesbutler/consumer_complaints", "clarify"): 30,
    ("clinc/oos-eval", "clarify"): 80,
}


def build():
    base_path = P42_ROOT / "partitions.tsv"
    base_manifest = json.loads((P42_ROOT / "manifest.json").read_text())
    if sha256(base_path.read_bytes()).hexdigest() != base_manifest["sha256"]:
        raise ValueError("Phase 4.2 partitions checksum mismatch")

    base = pd.read_csv(base_path, sep="\t")
    known = Overlap(base.text)

    added = []
    rejected = Counter()

    # 1. Curated Tamil, Thanglish, and English cases
    cases = pd.read_csv(ROOT / "cases.tsv", sep="\t")
    for i, row in enumerate(cases.itertuples()):
        text = str(row.text).strip()
        if not text or sanitize(text)[1] or PII.search(text):
            rejected["authored_privacy_or_empty"] += 1
            continue
        if known.contains(text):
            rejected["authored_overlap"] += 1
            continue
        known.add(text)
        added.append([f"p44-case-{i}", row.split, row.language, row.label, text, "phase44-authored"])

    # 2. Acquired external datasets (deterministic hash-ordered train/val split, zero overlap with test/external)
    acq = pd.read_csv(ROOT / "acquired.tsv", sep="\t")
    acq = acq.iloc[
        sorted(range(len(acq)), key=lambda i: sha256(f"aran-p44:{acq.iloc[i]['case_id']}".encode()).digest())
    ].reset_index(drop=True)

    train_counts = Counter()
    val_counts = Counter()
    for row in acq.itertuples():
        key = (row.source, row.label)
        text = str(row.text).strip()
        if not text or sanitize(text)[1] or PII.search(text):
            rejected["acq_privacy_or_empty"] += 1
            continue
        if known.contains(text):
            rejected["acq_overlap"] += 1
            continue
        if train_counts[key] < TRAIN_CAPS.get(key, 0):
            known.add(text)
            added.append([row.case_id, "train", row.language, row.label, text, row.source])
            train_counts[key] += 1
        elif val_counts[key] < VAL_CAPS.get(key, 0):
            known.add(text)
            added.append([row.case_id, "validation", row.language, row.label, text, row.source])
            val_counts[key] += 1

    all_rows = pd.concat([base, pd.DataFrame(added, columns=COLUMNS)], ignore_index=True)
    out_path = ROOT / "partitions.tsv"
    all_rows.to_csv(out_path, sep="\t", index=False)

    manifest = {
        "sha256": sha256(out_path.read_bytes()).hexdigest(),
        "base_partitions_sha256": base_manifest["sha256"],
        "acquired_manifest_sha256": json.loads((ROOT / "acquired_manifest.json").read_text())["sha256"],
        "added_total": len(added),
        "rejected": dict(rejected),
        "splits": all_rows.groupby(["split", "source"]).size().rename("count").reset_index().to_dict("records"),
        "languages": all_rows.language.value_counts().to_dict(),
        "labels": all_rows.label.value_counts().to_dict(),
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Built {out_path}: {len(all_rows)} rows (+{len(added)} added, rejected={dict(rejected)})")
    print("Train labels:\n", all_rows[all_rows.split == "train"].label.value_counts().to_dict())
    print("Train languages:\n", all_rows[all_rows.split == "train"].language.value_counts().to_dict())


if __name__ == "__main__":
    build()
