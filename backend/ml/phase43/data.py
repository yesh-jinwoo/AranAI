"""Build Phase 4.3 expanded corpus: keep test and external splits 100% frozen."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

import pandas as pd

from app.agent.privacy import sanitize
from ml.phase41.optimization.data import COLUMNS, Overlap, fetch
from ml.phase41.prepare import CLINC, PII
from ml.phase42.data import ROOT as P42_ROOT

ROOT = Path(__file__).resolve().parent
CRIME_TERMS = re.compile(r"\b(?:stolen|fraud|fraudulent|unauthori[sz]ed|hack\w*|phish\w*|scam\w*|theft|blackmail\w*|extort\w*)\b", re.I)
TARGET_CLARIFY_TRAIN = 2000


def build():
    base_path = P42_ROOT / "partitions.tsv"
    base_manifest = json.loads((P42_ROOT / "manifest.json").read_text())
    if sha256(base_path.read_bytes()).hexdigest() != base_manifest["sha256"]:
        raise ValueError("Phase 4.2 partitions checksum mismatch")

    base = pd.read_csv(base_path, sep="\t")
    known = Overlap(base.text)
    extra = pd.read_csv(ROOT / "cases.tsv", sep="\t")

    accepted = []
    rejected = Counter()

    for i, row in enumerate(extra.itertuples()):
        text = str(row.text).strip()
        if not text or sanitize(text)[1] or PII.search(text):
            rejected["authored_privacy_or_empty"] += 1
            continue
        if known.contains(text):
            rejected["authored_overlap"] += 1
            continue
        known.add(text)
        accepted.append([f"p43-{i}", row.split, row.language, row.label, text, "phase43-authored"])

    existing_clarify_train = int(((base.split == "train") & (base.label == "clarify")).sum())
    existing_clarify_train += sum(1 for r in accepted if r[1] == "train" and r[3] == "clarify")

    upstream = json.loads(fetch(CLINC))
    clinc_added = 0
    # Deterministic hash order across CLINC train utterances (CC BY 3.0)
    clinc_rows = list(enumerate(upstream["train"]))
    clinc_rows.sort(key=lambda pair: sha256(f"aran-p43-clinc:{pair[0]}".encode()).digest())

    for idx, (text, intent) in clinc_rows:
        if existing_clarify_train + clinc_added >= TARGET_CLARIFY_TRAIN:
            break
        clean = str(text).strip()
        if not clean or sanitize(clean)[1] or PII.search(clean) or CRIME_TERMS.search(clean):
            rejected["clinc_filtered"] += 1
            continue
        if known.contains(clean):
            rejected["clinc_overlap"] += 1
            continue
        known.add(clean)
        accepted.append([f"clinc-p43-{intent}-{idx}", "train", "en", "clarify", clean, "clinc-expanded"])
        clinc_added += 1

    all_rows = pd.concat([base, pd.DataFrame(accepted, columns=COLUMNS)], ignore_index=True)
    out_path = ROOT / "partitions.tsv"
    all_rows.to_csv(out_path, sep="\t", index=False)

    manifest = {
        "sha256": sha256(out_path.read_bytes()).hexdigest(),
        "base_partitions_sha256": base_manifest["sha256"],
        "added_authored": len(accepted) - clinc_added,
        "added_clinc_cc_by_3": clinc_added,
        "rejected": dict(rejected),
        "splits": all_rows.groupby(["split", "source"]).size().rename("count").reset_index().to_dict("records"),
        "languages": all_rows.language.value_counts().to_dict(),
        "labels": all_rows.label.value_counts().to_dict(),
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Built {out_path}: {len(all_rows)} rows (+{len(accepted)} added: {len(accepted)-clinc_added} authored, {clinc_added} CLINC)")
    print("Train distribution:", all_rows[all_rows.split == "train"].label.value_counts().to_dict())


if __name__ == "__main__":
    build()
